import datetime
import os
import random
import re
import threading
from typing import Optional

import discord
from discord import app_commands
from flask import Flask

# --- Веб-сервер для Render ---
app = Flask(__name__)


@app.route("/")
def healthcheck():
    return "ERA RP bot is alive", 200


def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


# --- Доступ к админ-командам (ЭРА РП) ---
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

    if guild.owner_id == interaction.user.id:
        return True
    if interaction.user.guild_permissions.administrator:
        return True

    for role in interaction.user.roles:
        if role.id in ALLOWED_ROLE_IDS:
            return True
        name = role.name.lower()
        if any(keyword in name for keyword in ALLOWED_ROLE_KEYWORDS):
            return True

    return False


async def reject_not_admin(interaction: discord.Interaction):
    await interaction.response.send_message(
        "Эта команда доступна только руководству и администрации ЭРА РП.",
        ephemeral=True,
    )


# --- Настройка бота ---
intents = discord.Intents.default()
intents.members = True


class EraBot(discord.Client):
    def __init__(self):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        try:
            await self.tree.sync()
        except Exception as e:
            print(f"Ошибка синхронизации команд: {e}")


bot = EraBot()


@bot.event
async def on_ready():
    print(f"Бот запущен как {bot.user} (ID: {bot.user.id})")


# --- Базовые и админ-команды ---
@bot.tree.command(name="инфо", description="Информация о сервере ЭРА РП")
async def info_cmd(interaction: discord.Interaction):
    guild = interaction.guild
    if guild is None:
        await interaction.response.send_message("Команда работает только на сервере.", ephemeral=True)
        return

    embed = discord.Embed(title=f"Информация — {guild.name}", color=discord.Color.blurple())
    embed.add_field(name="Участников", value=str(guild.member_count or 0), inline=True)
    embed.add_field(name="Ролей", value=str(len(guild.roles)), inline=True)
    embed.add_field(name="Текстовых каналов", value=str(len(guild.text_channels)), inline=True)
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="выдачароли", description="Выдать роль участнику")
@app_commands.describe(участник="Кому выдать роль", роль="Какую роль выдать")
async def give_role_cmd(interaction: discord.Interaction, участник: discord.Member, роль: discord.Role):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    me = interaction.guild.me if interaction.guild else None
    if me is None or роль >= me.top_role:
        await interaction.response.send_message("Роль бота ниже целевой.", ephemeral=True)
        return
    await участник.add_roles(роль, reason=f"Выдано {interaction.user}")
    await interaction.response.send_message(f"Роль {роль.mention} выдана {участник.mention}.", ephemeral=True)


@bot.tree.command(name="снятьроль", description="Забрать роль у участника")
@app_commands.describe(участник="У кого забрать роль", роль="Какую роль забрать")
async def remove_role_cmd(interaction: discord.Interaction, участник: discord.Member, роль: discord.Role):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    me = interaction.guild.me if interaction.guild else None
    if me is None or роль >= me.top_role:
        await interaction.response.send_message("Роль бота ниже целевой.", ephemeral=True)
        return
    await участник.remove_roles(роль, reason=f"Снято {interaction.user}")
    await interaction.response.send_message(f"Роль {роль.mention} снята с {участник.mention}.", ephemeral=True)


@bot.tree.command(name="ник", description="Изменить никнейм участнику")
@app_commands.describe(участник="Участник", новый_ник="Новый ник (пусто — сбросить)")
async def nick_cmd(interaction: discord.Interaction, участник: discord.Member, новый_ник: Optional[str] = None):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    try:
        await участник.edit(nick=новый_ник, reason=f"Изменено {interaction.user}")
    except discord.Forbidden:
        await interaction.response.send_message("Не хватает прав для смены ника.", ephemeral=True)
        return
    msg = f"Ник {участник.mention} сброшен." if not новый_ник else f"Новый ник {участник.mention}: **{новый_ник}**."
    await interaction.response.send_message(msg, ephemeral=True)


@bot.tree.command(name="кик", description="Кикнуть участника")
@app_commands.describe(участник="Кого кикнуть", причина="Причина")
async def kick_cmd(interaction: discord.Interaction, участник: discord.Member, причина: str = "Не указана"):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    try:
        await участник.kick(reason=f"{причина} ({interaction.user})")
    except discord.Forbidden:
        await interaction.response.send_message("Не удалось кикнуть участника.", ephemeral=True)
        return
    await interaction.response.send_message(f"Участник **{участник}** кикнут. Причина: {причина}")


@bot.tree.command(name="бан", description="Забанить участника")
@app_commands.describe(участник="Кого забанить", причина="Причина", удалить_дней="Дней сообщений (0-7)")
async def ban_cmd(interaction: discord.Interaction, участник: discord.Member, причина: str = "Не указана", удалить_дней: int = 0):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    days = max(0, min(7, удалить_дней))
    try:
        await участник.ban(delete_message_days=days, reason=f"{причина} ({interaction.user})")
    except discord.Forbidden:
        await interaction.response.send_message("Не удалось забанить участника.", ephemeral=True)
        return
    await interaction.response.send_message(f"Участник **{участник}** забанен. Причина: {причина}")


@bot.tree.command(name="мут", description="Выдать тайм-аут участнику")
@app_commands.describe(участник="Кого замутить", минуты="Минут (1-40320)", причина="Причина")
async def mute_cmd(interaction: discord.Interaction, участник: discord.Member, минуты: int, причина: str = "Не указана"):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    if not 1 <= минуты <= 40320:
        await interaction.response.send_message("Укажи от 1 до 40320 минут.", ephemeral=True)
        return
    until = discord.utils.utcnow() + datetime.timedelta(minutes=минуты)
    try:
        await участник.timeout(until, reason=f"{причина} ({interaction.user})")
    except discord.Forbidden:
        await interaction.response.send_message("Не удалось выдать мут.", ephemeral=True)
        return
    await interaction.response.send_message(f"{участник.mention} замучен на **{минуты} мин.** Причина: {причина}")


@bot.tree.command(name="размут", description="Снять тайм-аут")
@app_commands.describe(участник="С кого снять мут")
async def unmute_cmd(interaction: discord.Interaction, участник: discord.Member):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    await участник.timeout(None, reason=f"Снято {interaction.user}")
    await interaction.response.send_message(f"Мут с {участник.mention} снят.", ephemeral=True)


@bot.tree.command(name="пред", description="Выдать предупреждение в ЛС и чат")
@app_commands.describe(участник="Кому выдать пред", причина="Причина")
async def warn_cmd(interaction: discord.Interaction, участник: discord.Member, причина: str = "Нарушение правил"):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    dm_ok = True
    try:
        await участник.send(f"Предупреждение на сервере **{interaction.guild.name}**: {причина}")
    except discord.Forbidden:
        dm_ok = False
    await interaction.response.send_message(
        f"Пред для {участник.mention}: {причина} ({'ЛС отправлено' if dm_ok else 'ЛС закрыто'})."
    )


@bot.tree.command(name="очистка", description="Удалить последние сообщения (1-100)")
@app_commands.describe(количество="Сколько удалить")
async def clear_cmd(interaction: discord.Interaction, количество: int):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    if not isinstance(interaction.channel, discord.TextChannel) or not 1 <= количество <= 100:
        await interaction.response.send_message("Укажи число от 1 до 100 в текстовом канале.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    deleted = await interaction.channel.purge(limit=количество)
    await interaction.followup.send(f"Удалено: **{len(deleted)}**.", ephemeral=True)


@bot.tree.command(name="закрыть", description="Закрыть текущий канал для @everyone")
async def lock_cmd(interaction: discord.Interaction):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    if isinstance(interaction.channel, discord.TextChannel) and interaction.guild:
        await interaction.channel.set_permissions(interaction.guild.default_role, send_messages=False)
        await interaction.response.send_message(f"Канал {interaction.channel.mention} закрыт.")


@bot.tree.command(name="открыть", description="Открыть текущий канал для @everyone")
async def unlock_cmd(interaction: discord.Interaction):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    if isinstance(interaction.channel, discord.TextChannel) and interaction.guild:
        await interaction.channel.set_permissions(interaction.guild.default_role, send_messages=None)
        await interaction.response.send_message(f"Канал {interaction.channel.mention} открыт.")


@bot.tree.command(name="медленный", description="Задать slowmode в секундах")
@app_commands.describe(секунды="0-21600")
async def slowmode_cmd(interaction: discord.Interaction, секунды: int):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    if isinstance(interaction.channel, discord.TextChannel) and 0 <= секунды <= 21600:
        await interaction.channel.edit(slowmode_delay=секунды)
        await interaction.response.send_message(f"Slowmode: **{секунды} сек.**", ephemeral=True)


@bot.tree.command(name="объявление", description="Отправить embed-объявление")
@app_commands.describe(заголовок="Заголовок", текст="Текст", канал="Канал")
async def announce_cmd(interaction: discord.Interaction, заголовок: str, текст: str, канал: Optional[discord.TextChannel] = None):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    target = канал or interaction.channel
    if not isinstance(target, discord.TextChannel):
        return
    embed = discord.Embed(title=заголовок, description=текст, color=discord.Color.blue(), timestamp=discord.utils.utcnow())
    embed.set_footer(text=f"ЭРА РП • {interaction.user.display_name}")
    await target.send(embed=embed)
    await interaction.response.send_message(f"Отправлено в {target.mention}.", ephemeral=True)


@bot.tree.command(name="написать", description="Отправить текст от имени бота")
@app_commands.describe(текст="Сообщение", канал="Канал")
async def say_cmd(interaction: discord.Interaction, текст: str, канал: Optional[discord.TextChannel] = None):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    target = канал or interaction.channel
    if not isinstance(target, discord.TextChannel):
        return
    await target.send(текст)
    await interaction.response.send_message(f"Отправлено в {target.mention}.", ephemeral=True)


# --- 20 дополнительных админ-утилит ---
@bot.tree.command(name="разбан", description="Разбанить пользователя по ID")
@app_commands.describe(user_id="Discord ID пользователя", причина="Причина")
async def unban_cmd(interaction: discord.Interaction, user_id: str, причина: str = "Разбан"):
    if not is_admin(interaction) or not interaction.guild:
        await reject_not_admin(interaction)
        return
    try:
        uid = int(user_id)
    except ValueError:
        await interaction.response.send_message("Некорректный ID.", ephemeral=True)
        return
    await interaction.guild.unban(discord.Object(id=uid), reason=f"{причина} ({interaction.user})")
    await interaction.response.send_message(f"Пользователь `{uid}` разбанен.", ephemeral=True)


@bot.tree.command(name="таймаут_инфо", description="Проверить активный мут участника")
@app_commands.describe(участник="Участник")
async def mute_info_cmd(interaction: discord.Interaction, участник: discord.Member):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    until = участник.timed_out_until
    text = f"Мут до: <t:{int(until.timestamp())}:F>" if until else "Активного мута нет."
    await interaction.response.send_message(f"{участник.mention} — {text}", ephemeral=True)


@bot.tree.command(name="очистка_от", description="Удалить сообщения участника в канале")
@app_commands.describe(участник="Чьи сообщения удалить", лимит="Проверить последних (1-100)")
async def clear_user_cmd(interaction: discord.Interaction, участник: discord.Member, лимит: int = 50):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await reject_not_admin(interaction)
        return
    await interaction.response.defer(ephemeral=True)
    deleted = await interaction.channel.purge(limit=max(1, min(100, лимит)), check=lambda m: m.author.id == участник.id)
    await interaction.followup.send(f"Удалено сообщений {участник.mention}: **{len(deleted)}**.", ephemeral=True)


@bot.tree.command(name="очистка_бот", description="Удалить сообщения бота в канале")
@app_commands.describe(лимит="Проверить последних (1-100)")
async def clear_bot_cmd(interaction: discord.Interaction, лимит: int = 50):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await reject_not_admin(interaction)
        return
    await interaction.response.defer(ephemeral=True)
    deleted = await interaction.channel.purge(limit=max(1, min(100, лимит)), check=lambda m: m.author == bot.user)
    await interaction.followup.send(f"Удалено сообщений бота: **{len(deleted)}**.", ephemeral=True)


@bot.tree.command(name="очистка_слова", description="Удалить сообщения с указанным словом")
@app_commands.describe(слово="Слово или фраза", лимит="Проверить последних (1-100)")
async def clear_word_cmd(interaction: discord.Interaction, слово: str, лимит: int = 50):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await reject_not_admin(interaction)
        return
    needle = слово.lower()
    await interaction.response.defer(ephemeral=True)
    deleted = await interaction.channel.purge(limit=max(1, min(100, лимит)), check=lambda m: needle in (m.content or "").lower())
    await interaction.followup.send(f"Удалено с `{слово}`: **{len(deleted)}**.", ephemeral=True)


@bot.tree.command(name="очистка_ссылки", description="Удалить сообщения со ссылками")
@app_commands.describe(лимит="Проверить последних (1-100)")
async def clear_links_cmd(interaction: discord.Interaction, лимит: int = 50):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await reject_not_admin(interaction)
        return
    pattern = re.compile(r"https?://\S+", re.IGNORECASE)
    await interaction.response.defer(ephemeral=True)
    deleted = await interaction.channel.purge(limit=max(1, min(100, лимит)), check=lambda m: bool(pattern.search(m.content or "")))
    await interaction.followup.send(f"Удалено сообщений со ссылками: **{len(deleted)}**.", ephemeral=True)


@bot.tree.command(name="тема", description="Изменить тему текущего канала")
@app_commands.describe(текст="Новая тема канала")
async def topic_cmd(interaction: discord.Interaction, текст: str):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await reject_not_admin(interaction)
        return
    await interaction.channel.edit(topic=текст[:1024])
    await interaction.response.send_message("Тема канала обновлена.", ephemeral=True)


@bot.tree.command(name="переименовать", description="Переименовать текущий канал")
@app_commands.describe(название="Новое название")
async def rename_cmd(interaction: discord.Interaction, название: str):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await reject_not_admin(interaction)
        return
    await interaction.channel.edit(name=название[:100])
    await interaction.response.send_message(f"Канал переименован в **{название}**.", ephemeral=True)


@bot.tree.command(name="клон", description="Создать копию текущего канала")
async def clone_cmd(interaction: discord.Interaction):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await reject_not_admin(interaction)
        return
    new_ch = await interaction.channel.clone(reason=f"Клон от {interaction.user}")
    await interaction.response.send_message(f"Создан канал {new_ch.mention}.", ephemeral=True)


@bot.tree.command(name="архив", description="Закрыть просмотр и отправку для @everyone")
async def archive_cmd(interaction: discord.Interaction):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel) or not interaction.guild:
        await reject_not_admin(interaction)
        return
    await interaction.channel.set_permissions(interaction.guild.default_role, view_channel=False, send_messages=False)
    await interaction.response.send_message(f"Канал {interaction.channel.mention} скрыт в архив.", ephemeral=True)


@bot.tree.command(name="разархив", description="Вернуть просмотр и доступ канала")
async def unarchive_cmd(interaction: discord.Interaction):
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel) or not interaction.guild:
        await reject_not_admin(interaction)
        return
    await interaction.channel.set_permissions(interaction.guild.default_role, view_channel=None, send_messages=None)
    await interaction.response.send_message(f"Канал {interaction.channel.mention} возвращён.", ephemeral=True)


@bot.tree.command(name="создать_роль", description="Создать роль на сервере")
@app_commands.describe(название="Название роли")
async def create_role_cmd(interaction: discord.Interaction, название: str):
    if not is_admin(interaction) or not interaction.guild:
        await reject_not_admin(interaction)
        return
    role = await interaction.guild.create_role(name=название, reason=f"Создано {interaction.user}")
    await interaction.response.send_message(f"Создана роль {role.mention}.", ephemeral=True)


@bot.tree.command(name="удалить_роль", description="Удалить роль")
@app_commands.describe(роль="Какую роль удалить")
async def delete_role_cmd(interaction: discord.Interaction, роль: discord.Role):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return
    me = interaction.guild.me if interaction.guild else None
        if me is None or роль >= me.top_role:
        await interaction.response.send_message("Роль выше роли бота.", ephemeral=True)
        return
            
