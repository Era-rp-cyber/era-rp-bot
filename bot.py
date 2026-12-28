import datetime
import os
import random
import re
import threading
from typing import Optional

import discord
from discord import app_commands
from flask import Flask

app = Flask(__name__)


@app.route("/")
def healthcheck():
    return "ERA RP bot is alive", 200


def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


ALLOWED_USER_IDS = set()

ALLOWED_ROLE_IDS = {
    1581386641052934154,
    1576685335725744304,
    1576685335725744306,
    1576685335725744307,
}

ALLOWED_ROLE_KEYWORDS = (
    "владелец",
    "администратор",
    "ст. администратор",
    "ст администратор",
    "старший администратор",
)


def is_admin(interaction: discord.Interaction) -> bool:
    if interaction.user.id in ALLOWED_USER_IDS:
        return True
    guild = interaction.guild
    if guild is None or not isinstance(interaction.user, discord.Member):
        return False
    if guild.owner_id == interaction.user.id or interaction.user.guild_permissions.administrator:
        return True
    for role in interaction.user.roles:
        if role.id in ALLOWED_ROLE_IDS:
            return True
        if any(k in role.name.lower() for k in ALLOWED_ROLE_KEYWORDS):
            return True
    return False


async def deny(interaction: discord.Interaction):
    await interaction.response.send_message(
        "Эта команда доступна только руководству и администрации ЭРА РП.",
        ephemeral=True,
    )


intents = discord.Intents.default()
intents.members = True


class EraBot(discord.Client):
    def __init__(self):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        try:
            await self.tree.sync()
        except Exception as err:
            print(f"Sync warning: {err}")


bot = EraBot()


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} ({bot.user.id})")


# --- 1. Базовые и админ-команды (15) ---
@bot.tree.command(name="инфо", description="Информация о сервере ЭРА РП")
async def info_cmd(interaction: discord.Interaction):
    g = interaction.guild
    if not g:
        return
    emb = discord.Embed(title=f"Информация — {g.name}", color=discord.Color.blurple())
    emb.add_field(name="Участников", value=str(g.member_count or 0), inline=True)
    emb.add_field(name="Ролей", value=str(len(g.roles)), inline=True)
    emb.add_field(name="Каналов", value=str(len(g.text_channels)), inline=True)
    if g.icon:
        emb.set_thumbnail(url=g.icon.url)
    await interaction.response.send_message(embed=emb)


@bot.tree.command(name="выдачароли", description="Выдать роль участнику")
@app_commands.describe(участник="Участник", роль="Роль")
async def give_role_cmd(interaction: discord.Interaction, участник: discord.Member, роль: discord.Role):
    if not is_admin(interaction) or not interaction.guild or not interaction.guild.me:
        await deny(interaction)
        return
    if роль >= interaction.guild.me.top_role:
        await interaction.response.send_message("Роль выше роли бота.", ephemeral=True)
        return
    await участник.add_roles(роль, reason=f"By {interaction.user}")
    await interaction.response.send_message(f"Выдана {роль.mention} -> {участник.mention}.", ephemeral=True)


@bot.tree.command(name="снятьроль", description="Забрать роль у участника")
@app_commands.describe(участник="Участник", роль="Роль")
async def remove_role_cmd(interaction: discord.Interaction, участник: discord.Member, роль: discord.Role):
    if not is_admin(interaction) or not interaction.guild or not interaction.guild.me:
        await deny(interaction)
        return
    if роль >= interaction.guild.me.top_role:
        await interaction.response.send_message("Роль выше роли бота.", ephemeral=True)
        return
    await участник.remove_roles(роль, reason=f"By {interaction.user}")
    await interaction.response.send_message(f"Снята {роль.mention} с {участник.mention}.", ephemeral=True)


@bot.tree.command(name="ник", description="Изменить ник участнику")
@app_commands.describe(участник="Участник", новый_ник="Новый ник (пусто — сброс)")
async def nick_cmd(interaction: discord.Interaction, участник: discord.Member, новый_ник: Optional[str] = None):
    if not is_admin(interaction):
        await deny(interaction)
        return
    try:
        await участник.edit(nick=новый_ник, reason=f"By {interaction.user}")
    except discord.Forbidden:
        await interaction.response.send_message("Нет прав для смены ника.", ephemeral=True)
        return
    await interaction.response.send_message("Ник обновлён.", ephemeral=True)


@bot.tree.command(name="кик", description="Кикнуть участника")
@app_commands.describe(участник="Участник", причина="Причина")
async def kick_cmd(interaction: discord.Interaction, участник: discord.Member, причина: str = "Не указана"):
    if not is_admin(interaction):
        await deny(interaction)
        return
    await участник.kick(reason=f"{причина} ({interaction.user})")
    await interaction.response.send_message(f"Кикнут **{участник}**. Причина: {причина}")


@bot.tree.command(name="бан", description="Забанить участника")
@app_commands.describe(участник="Участник", причина="Причина", удалить_дней="0-7")
async def ban_cmd(interaction: discord.Interaction, участник: discord.Member, причина: str = "Не указана", удалить_дней: int = 0):
    if not is_admin(interaction):
        await deny(interaction)
        return
    await участник.ban(delete_message_days=max(0, min(7, удалить_дней)), reason=f"{причина} ({interaction.user})")
    await interaction.response.send_message(f"Забанен **{участник}**. Причина: {причина}")


@bot.tree.command(name="мут", description="Выдать тайм-аут")
@app_commands.describe(участник="Участник", минуты="1-40320", причина="Причина")
async def mute_cmd(interaction: discord.Interaction, участник: discord.Member, минуты: int, причина: str = "Не указана"):
    if not is_admin(interaction):
        await deny(interaction)
        return
    until = discord.utils.utcnow() + datetime.timedelta(minutes=max(1, min(40320, минуты)))
    await участник.timeout(until, reason=f"{причина} ({interaction.user})")
    await interaction.response.send_message(f"{участник.mention} замучен на {минуты} мин.")


@bot.tree.command(name="размут", description="Снять тайм-аут")
@app_commands.describe(участник="Участник")
async def unmute_cmd(interaction: discord.Interaction, участник: discord.Member):
    if not is_admin(interaction):
        await deny(interaction)
        return
    await участник.timeout(None, reason=f"By {interaction.user}")
    await interaction.response.send_message(f"Мут снят с {участник.mention}.", ephemeral=True)


@bot.tree.command(name="пред", description="Выдать предупреждение")
@app_commands.describe(участник="Участник", причина="Причина")
async def warn_cmd(interaction: discord.Interaction, участник: discord.Member, причина: str = "Нарушение правил"):
    if not is_admin(interaction) or not interaction.guild:
        await deny(interaction)
        return
    try:
        await участник.send(f"Предупреждение на **{interaction.guild.name}**: {причина}")
    except discord.Forbidden:
        pass
    await interaction.response.send_message(f"Пред для {участник.mention}: {причина}")


@bot.tree.command(name="очистка", description="Удалить сообщения (1-100)")
@app_commands.describe(количество="Сколько")
async def clear_cmd(interaction: discord.Interaction, количество: int):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    await interaction.response.defer(ephemeral=True)
    deleted = await interaction.channel.purge(limit=max(1, min(100, количество)))
    await interaction.followup.send(f"Удалено: {len(deleted)}", ephemeral=True)


@bot.tree.command(name="закрыть", description="Закрыть канал для @everyone")
async def lock_cmd(interaction: discord.Interaction):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel) or not interaction.guild:
        await deny(interaction)
        return
    await interaction.channel.set_permissions(interaction.guild.default_role, send_messages=False)
    await interaction.response.send_message("Канал закрыт.")


@bot.tree.command(name="открыть", description="Открыть канал для @everyone")
async def unlock_cmd(interaction: discord.Interaction):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel) or not interaction.guild:
        await deny(interaction)
        return
    await interaction.channel.set_permissions(interaction.guild.default_role, send_messages=None)
    await interaction.response.send_message("Канал открыт.")


@bot.tree.command(name="медленный", description="Slowmode (0-21600)")
@app_commands.describe(секунды="Секунды")
async def slowmode_cmd(interaction: discord.Interaction, секунды: int):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    await interaction.channel.edit(slowmode_delay=max(0, min(21600, секунды)))
    await interaction.response.send_message(f"Slowmode: {секунды} сек.", ephemeral=True)


@bot.tree.command(name="объявление", description="Embed-объявление")
@app_commands.describe(заголовок="Заголовок", текст="Текст", канал="Канал")
async def announce_cmd(interaction: discord.Interaction, заголовок: str, текст: str, канал: Optional[discord.TextChannel] = None):
    if not is_admin(interaction):
        await deny(interaction)
        return
    target = канал or interaction.channel
    if not isinstance(target, discord.TextChannel):
        return
    emb = discord.Embed(title=заголовок, description=текст, color=discord.Color.blue())
    await target.send(embed=emb)
    await interaction.response.send_message("Отправлено.", ephemeral=True)


@bot.tree.command(name="написать", description="Написать от имени бота")
@app_commands.describe(текст="Текст", канал="Канал")
async def say_cmd(interaction: discord.Interaction, текст: str, канал: Optional[discord.TextChannel] = None):
    if not is_admin(interaction):
        await deny(interaction)
        return
    target = канал or interaction.channel
    if not isinstance(target, discord.TextChannel):
        return
    await target.send(текст)
    await interaction.response.send_message("Отправлено.", ephemeral=True)


# --- 2. Ещё 20 утилит ---
@bot.tree.command(name="разбан", description="Разбанить по ID")
@app_commands.describe(user_id="ID", причина="Причина")
async def unban_cmd(interaction: discord.Interaction, user_id: str, причина: str = "Разбан"):
    if not is_admin(interaction) or not interaction.guild:
        await deny(interaction)
        return
    await interaction.guild.unban(discord.Object(id=int(user_id)), reason=f"{причина} ({interaction.user})")
    await interaction.response.send_message(f"Разбанен `{user_id}`.", ephemeral=True)


@bot.tree.command(name="таймаут_инфо", description="Проверить активный мут")
@app_commands.describe(участник="Участник")
async def mute_info_cmd(interaction: discord.Interaction, участник: discord.Member):
    if not is_admin(interaction):
        await deny(interaction)
        return
    u = участник.timed_out_until
    msg = f"Мут до <t:{int(u.timestamp())}:F>" if u else "Мута нет."
    await interaction.response.send_message(f"{участник.mention}: {msg}", ephemeral=True)


@bot.tree.command(name="очистка_от", description="Удалить сообщения участника")
@app_commands.describe(участник="Участник", лимит="1-100")
async def clear_user_cmd(interaction: discord.Interaction, участник: discord.Member, лимит: int = 50):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    await interaction.response.defer(ephemeral=True)
    d = await interaction.channel.purge(limit=max(1, min(100, лимит)), check=lambda m: m.author.id == участник.id)
    await interaction.followup.send(f"Удалено: {len(d)}", ephemeral=True)


@bot.tree.command(name="очистка_бот", description="Удалить сообщения бота")
@app_commands.describe(лимит="1-100")
async def clear_bot_cmd(interaction: discord.Interaction, лимит: int = 50):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    await interaction.response.defer(ephemeral=True)
    d = await interaction.channel.purge(limit=max(1, min(100, лимит)), check=lambda m: m.author == bot.user)
    await interaction.followup.send(f"Удалено: {len(d)}", ephemeral=True)


@bot.tree.command(name="очистка_слова", description="Удалить сообщения со словом")
@app_commands.describe(слово="Слово", лимит="1-100")
async def clear_word_cmd(interaction: discord.Interaction, слово: str, лимит: int = 50):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    needle = слово.lower()
    await interaction.response.defer(ephemeral=True)
    d = await interaction.channel.purge(limit=max(1, min(100, лимит)), check=lambda m: needle in (m.content or "").lower())
    await interaction.followup.send(f"Удалено: {len(d)}", ephemeral=True)


@bot.tree.command(name="очистка_ссылки", description="Удалить сообщения со ссылками")
@app_commands.describe(лимит="1-100")
async def clear_links_cmd(interaction: discord.Interaction, лимит: int = 50):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    pat = re.compile(r"https?://\S+", re.IGNORECASE)
    await interaction.response.defer(ephemeral=True)
    d = await interaction.channel.purge(limit=max(1, min(100, лимит)), check=lambda m: bool(pat.search(m.content or "")))
    await interaction.followup.send(f"Удалено: {len(d)}", ephemeral=True)


@bot.tree.command(name="тема", description="Изменить тему канала")
@app_commands.describe(текст="Тема")
async def topic_cmd(interaction: discord.Interaction, текст: str):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    await interaction.channel.edit(topic=текст[:1024])
    await interaction.response.send_message("Тема обновлена.", ephemeral=True)


@bot.tree.command(name="переименовать", description="Переименовать канал")
@app_commands.describe(название="Название")
async def rename_cmd(interaction: discord.Interaction, название: str):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    await interaction.channel.edit(name=название[:100])
    await interaction.response.send_message("Канал переименован.", ephemeral=True)


@bot.tree.command(name="клон", description="Клонировать канал")
async def clone_cmd(interaction: discord.Interaction):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    ch = await interaction.channel.clone(reason=f"By {interaction.user}")
    await interaction.response.send_message(f"Создан {ch.mention}.", ephemeral=True)


@bot.tree.command(name="архив", description="Скрыть канал в архив")
async def archive_cmd(interaction: discord.Interaction):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel) or not interaction.guild:
        await deny(interaction)
        return
    await interaction.channel.set_permissions(interaction.guild.default_role, view_channel=False, send_messages=False)
    await interaction.response.send_message("В архиве.", ephemeral=True)


@bot.tree.command(name="разархив", description="Вернуть канал из архива")
async def unarchive_cmd(interaction: discord.Interaction):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel) or not interaction.guild:
        await deny(interaction)
        return
    await interaction.channel.set_permissions(interaction.guild.default_role, view_channel=None, send_messages=None)
    await interaction.response.send_message("Возвращён.", ephemeral=True)


@bot.tree.command(name="создать_роль", description="Создать роль")
@app_commands.describe(название="Название")
async def create_role_cmd(interaction: discord.Interaction, название: str):
    if not is_admin(interaction) or not interaction.guild:
        await deny(interaction)
        return
    r = await interaction.guild.create_role(name=название, reason=f"By {interaction.user}")
    await interaction.response.send_message(f"Создана {r.mention}.", ephemeral=True)


@bot.tree.command(name="удалить_роль", description="Удалить роль")
@app_commands.describe(роль="Роль")
async def delete_role_cmd(interaction: discord.Interaction, роль: discord.Role):
    if not is_admin(interaction) or not interaction.guild or not interaction.guild.me:
        await deny(interaction)
        return
    if роль >= interaction.guild.me.top_role:
        await interaction.response.send_message("Роль выше роли бота.", ephemeral=True)
        return
    name = роль.name
    await роль.delete(reason=f"By {interaction.user}")
    await interaction.response.send_message(f"Удалена **{name}**.", ephemeral=True)


@bot.tree.command(name="роли", description="Роли участника")
@app_commands.describe(участник="Участник")
async def roles_cmd(interaction: discord.Interaction, участник: discord.Member):
    if not is_admin(interaction) or not interaction.guild:
        await deny(interaction)
        return
    rs = [r.mention for r in участник.roles if r != interaction.guild.default_role]
    await interaction.response.send_message(", ".join(rs) or "нет", ephemeral=True)


@bot.tree.command(name="кто", description="Карточка участника")
@app_commands.describe(участник="Участник")
async def who_cmd(interaction: discord.Interaction, участник: discord.Member):
    if not is_admin(interaction):
        await deny(interaction)
        return
    emb = discord.Embed(title=str(участник), color=discord.Color.green())
    emb.add_field(name="ID", value=str(участник.id))
    emb.set_thumbnail(url=участник.display_avatar.url)
    await interaction.response.send_message(embed=emb, ephemeral=True)


@bot.tree.command(name="аватар", description="Аватар участника")
@app_commands.describe(участник="Участник")
async def avatar_cmd(interaction: discord.Interaction, участник: discord.Member):
    if not is_admin(interaction):
        await deny(interaction)
        return
    emb = discord.Embed(title=участник.display_name)
    emb.set_image(url=участник.display_avatar.url)
    await interaction.response.send_message(embed=emb, ephemeral=True)


@bot.tree.command(name="опрос", description="Быстрый опрос")
@app_commands.describe(вопрос="Вопрос")
async def poll_cmd(interaction: discord.Interaction, вопрос: str):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    m = await interaction.channel.send(f"📊 **Опрос:** {вопрос}")
    await m.add_reaction("👍")
    await m.add_reaction("👎")
    await interaction.response.send_message("Опубликовано.", ephemeral=True)


@bot.tree.command(name="режим_рп", description="Статус РП в теме канала")
@app_commands.describe(статус="Статус")
async def rp_mode_cmd(interaction: discord.Interaction, статус: str):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    await interaction.channel.edit(topic=f"ЭРА РП • {статус}"[:1024])
    await interaction.response.send_message("Обновлено.", ephemeral=True)


@bot.tree.command(name="пинг", description="Задержка бота")
async def ping_cmd(interaction: discord.Interaction):
    if not is_admin(interaction):
        await deny(interaction)
        retu
