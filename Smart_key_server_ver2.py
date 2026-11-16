import discord
import asyncio
import os
import winsound

from dotenv import load_dotenv


# =====================================
# 基本設定
# =====================================

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")

ESP32_IP = "192.168.0.156"
ESP32_PORT = 5000

# アラーム音声ファイル
# 自分のWAVファイルのパスに変更する
ALARM_SOUND_PATH = r"C:\Users\nitmc\Desktop\125I059\SmartKey\music\h-voice.wav"


# =====================================
# Discord設定
# =====================================

intents = discord.Intents.default()
intents.message_content = True

discord_client = discord.Client(intents=intents)

# Discord通知先
notify_channel = None


# =====================================
# TCP接続管理
# =====================================

reader = None
writer = None

connected_event = asyncio.Event()

# TCP送信の同時実行を防止
tcp_lock = asyncio.Lock()

# 接続監視タスク
tcp_task = None


# =====================================
# アラーム音声再生
# =====================================

def play_alarm():

    try:
        if os.path.isfile(ALARM_SOUND_PATH):

            # WAVファイルを非同期再生
            winsound.PlaySound(
                ALARM_SOUND_PATH,
                winsound.SND_FILENAME | winsound.SND_ASYNC
            )

        else:

            # ファイルがない場合はWindows標準音
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)

    except Exception as e:

        print("Alarm Sound Error:", repr(e))


# =====================================
# Discord通知
# =====================================

async def send_discord(message):

    if notify_channel is not None:

        try:
            await notify_channel.send(message)

        except Exception as e:
            print("Discord Send Error:", repr(e))

    else:
        print("Discord通知先が設定されていません:", message)


# =====================================
# ESP32からの受信処理
# =====================================

async def receive_esp32(reader):

    while True:

        data = await reader.readline()

        if not data:
            print("ESP32 Disconnected")
            break

        text = data.decode(
            "utf-8",
            errors="replace"
        ).strip()

        print("ESP32 RX:", text)

        # 開閉結果
        if text == "あけた":

            await send_discord(text)

        elif text == "しめた":

            await send_discord(text)

        # アラーム
        elif text == "ALARM":

            print("!!! ALARM !!!")

            play_alarm()

            await send_discord(
                "部屋から音漏れてんで"
            )

        else:

            print("ESP32 Message:", text)


# =====================================
# ESP32常時接続・自動再接続
# =====================================

async def tcp_connection_manager():

    global reader, writer

    while not discord_client.is_closed():

        try:

            print("ESP32 Connecting...")

            reader, writer = await asyncio.open_connection(
                ESP32_IP,
                ESP32_PORT
            )

            print("ESP32 Connected!")

            connected_event.set()

            # 接続中は受信を監視
            await receive_esp32(reader)

        except Exception as e:

            print("ESP32 Connection Error:", repr(e))

        finally:

            connected_event.clear()

            if writer is not None:

                writer.close()

                try:
                    await writer.wait_closed()
                except Exception:
                    pass

            reader = None
            writer = None

        print("ESP32 Reconnecting in 3 seconds...")

        await asyncio.sleep(3)


# =====================================
# ESP32へコマンド送信
# =====================================

async def send_to_esp32(message):

    global writer

    try:

        # 最大10秒間、接続を待つ
        await asyncio.wait_for(
            connected_event.wait(),
            timeout=10
        )

        async with tcp_lock:

            if writer is None or writer.is_closing():
                return False

            writer.write(
                (message + "\n").encode("utf-8")
            )

            await writer.drain()

            print("ESP32 TX:", message)

            return True

    except asyncio.TimeoutError:

        print("ESP32 Connection Timeout")
        return False

    except Exception as e:

        print("ESP32 Send Error:", repr(e))
        return False


# =====================================
# Discord起動
# =====================================

@discord_client.event
async def on_ready():

    global tcp_task

    print("Discordログインしました")
    print("Bot:", discord_client.user)

    # TCP接続管理を起動
    if tcp_task is None or tcp_task.done():

        tcp_task = asyncio.create_task(
            tcp_connection_manager()
        )


# =====================================
# Discordメッセージ受信
# =====================================

@discord_client.event
async def on_message(message):

    global notify_channel

    if message.author.bot:
        return

    print("Discord:", message.content)

    # あけて
    if message.content == "あけて":

        notify_channel = message.channel

        success = await send_to_esp32("OPEN")

        if success:
            await message.channel.send(
                "あけてもらってる"
            )

        else:
            await message.channel.send(
                "❌ ESP32との通信に失敗しました"
            )

    # しめて
    elif message.content == "しめて":

        notify_channel = message.channel

        success = await send_to_esp32("CLOSE")

        if success:
            await message.channel.send(
                "しめてもらってる"
            )

        else:
            await message.channel.send(
                "❌ ESP32との通信に失敗しました"
            )


# =====================================
# 起動
# =====================================

if not TOKEN:
    raise RuntimeError(
        "DISCORD_TOKEN が設定されていません"
    )

discord_client.run(TOKEN)