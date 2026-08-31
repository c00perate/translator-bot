import discord
from discord.ext import commands
import os
import asyncio
from dotenv import load_dotenv
from deep_translator import GoogleTranslator

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")

CHANNELS = {
    1331104393935720459: "en",
    1491217623051010208: "es",
    1491228142420099122: "pt",
}

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(
    command_prefix='&',
    intents=intents,
    activity=discord.Game(name="I'm translating it")
)

webhooks = {}

# Pre-build one translator per (source, target) pair so we're not
# constructing a new GoogleTranslator object on every message.
translators = {}
for src in CHANNELS.values():
    for tgt in CHANNELS.values():
        if src != tgt:
            translators[(src, tgt)] = GoogleTranslator(source=src, target=tgt)

# Separate translators for reply-quote translation (source is always 'auto')
reply_translators = {
    tgt: GoogleTranslator(source='auto', target=tgt)
    for tgt in CHANNELS.values()
}


async def translate_async(translator, text):
    # Runs the blocking network call in a worker thread so it doesn't
    # freeze the bot's event loop.
    return await asyncio.to_thread(translator.translate, text)


@bot.event
async def on_ready():
    print(f'{bot.user} is now running!')

    for channel_id in CHANNELS:
        channel = bot.get_channel(channel_id)
        hooks = await channel.webhooks()

        if hooks:
            webhooks[channel_id] = hooks[0]
        else:
            webhook = await channel.create_webhook(name="Translator")
            webhooks[channel_id] = webhook


async def relay_to_channel(message, text, source_lang, target_channel_id, target_lang, files):
    try:
        translator = translators[(source_lang, target_lang)]

        # Kick off main translation and (if needed) reply translation
        # at the same time instead of one after another.
        tasks = [translate_async(translator, text)]

        has_reply = message.reference and message.reference.resolved
        if has_reply:
            original = message.reference.resolved.content[:100]
            tasks.append(translate_async(reply_translators[target_lang], original))

        results = await asyncio.gather(*tasks)
        translated = results[0]

        if not translated or not translated.strip():
            translated = text

        if has_reply:
            translated = f"> {results[1]}\n{translated}"

        webhook = webhooks[target_channel_id]

        kwargs = {
            "content": translated,
            "username": message.author.display_name,
            "avatar_url": message.author.display_avatar.url,
        }

        if files:
            kwargs["files"] = files

        if message.embeds:
            kwargs["embeds"] = message.embeds

        await webhook.send(**kwargs)

    except Exception as e:
        print(e)


@bot.event
async def on_message(message):
    if message.author == bot.user or message.webhook_id is not None:
        return

    if message.channel.id not in CHANNELS:
        return

    source_lang = CHANNELS[message.channel.id]
    text = message.content or ""

    if not text.strip():
        text = f"[forwarded message]\n{message.jump_url}"

    files = []
    for a in message.attachments:
        try:
            files.append(await a.to_file())
        except Exception:
            pass

    # Fan out to all target channels at once instead of one at a time.
    await asyncio.gather(*(
        relay_to_channel(message, text, source_lang, target_channel_id, target_lang, files)
        for target_channel_id, target_lang in CHANNELS.items()
        if target_channel_id != message.channel.id
    ))

    await bot.process_commands(message)

bot.run(TOKEN)