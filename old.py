import discord
from discord.ext import commands
import os
from dotenv import load_dotenv
from deep_translator import GoogleTranslator

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN") 

CHANNELS = {
    1286173476427923495: "en",  #channel in english
    1500650970403831838: "es",  #channel in spanish
    1286173476649963534: "pt",  #channel in portuguese 
    1286173476649963531: "fr",  #channel in french
    1286173476649963532: "de",  #channel in german
    1503801824354766981: "ru"   #channel in russian
}

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(
    command_prefix = '&',
    intents = intents,
    activity = discord.Game(name="I'm translating it")
)

webhooks = {}

@bot.event
async def on_ready():
    print(f'{bot.user} is now running!')

    for channel_id in CHANNELS:
        channel = bot.get_channel(channel_id)
        hooks = await channel.webhooks()

        if hooks:
            webhooks[channel_id] = hooks[0]
        else:
            webhook = await channel.create_webhook(name = "Translator")
            webhooks[channel_id] = webhook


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


    for target_channel_id, target_lang in CHANNELS.items():
        if target_channel_id == message.channel.id:
            continue

        try:
            translated = GoogleTranslator(
                source = source_lang,
                target = target_lang
            ).translate(text)

            if not translated or not translated.strip():
                translated = text 
            
            if message.reference and message.reference.resolved:
                original = message.reference.resolved.content[:100]

                original_translated = GoogleTranslator(
                    source = 'auto',
                    target = target_lang
                ).translate(original)

                translated = f"> {original_translated}\n{translated}"
            
            files = []
            for a in message.attachments:
                try:
                    files.append(await a.to_file())
                except:
                    pass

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

    await bot.process_commands(message)

bot.run(TOKEN)