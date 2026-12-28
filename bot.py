ALLOWED_USER_IDS = set()

ALLOWED_ROLE_IDS = {
    1581386641052934154,  # роль (добавлена позже остальных)
    1576685335725744304,  # роль из базового набора (Владелец / Ст. администратор / Администратор)
    1576685335725744306,  # роль из базового набора
    1576685335725744307,  # роль из базового набора
}

import datetime
import os
import threading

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


# --- Настройка бота ---
intents = discord.Intents.default()
intents.members = True


class EraBot(discord.Client):
    def __init__(self):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.tree.sync()


bot = EraBot()


def is_admin(interaction: discord.Interaction) -> bool:
    return bool(
        interaction.guild
        and isinstance(interaction.user, discord.Member)
        and interaction.user.guild_permissions.administrator
    )


async def reject_not_admin(interaction: discord.Interaction):
    await interaction.response.send_message(
        "Эта команда доступна только администраторам.",
        ephemeral=True,
    )


@bot.event
async def on_ready():
    print(f"Бот запущен как {bot.user} (ID: {bot.user.id})")


# --- Базовые команды ---
@bot.tree.command(name="инфо", description="Информация о сервере ЭРА РП")
async def info_cmd(interaction: discord.Interaction):
    guild = interaction.guild
    if guild is None:
        await interaction.response.send_message("Команда работает только на сервере.", ephemeral=True)
        return

    embed = discord.Embed(
        title=f"Информация — {guild.name}",
        color=discord.Color.blurple(),
    )
    embed.add_field(name="Участников", value=str(guild.member_count or 0), inline=True)
    embed.add_field(name="Ролей", value=str(len(guild.roles)), inline=True)
    embed.add_field(name="Текстовых каналов", value=str(len(guild.text_channels)), inline=True)
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)

    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="выдачароли", description="Выдать роль участнику (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(участник="Кому выдать роль", роль="Какую роль выдать")
async def give_role_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    роль: discord.Role,
):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    me = interaction.guild.me if interaction.guild else None
    if me is None or роль >= me.top_role:
        await interaction.response.send_message(
            "Не могу выдать эту роль: подними роль бота выше целевой в настройках сервера.",
            ephemeral=True,
        )
        return

    await участник.add_roles(роль, reason=f"Выдано админом {interaction.user}")
    await interaction.response.send_message(
        f"Роль {роль.mention} выдана участнику {участник.mention}.",
        ephemeral=True,
    )


# --- Роли и ники ---
@bot.tree.command(name="снятьроль", description="Забрать роль у участника (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(участник="У кого забрать роль", роль="Какую роль забрать")
async def remove_role_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    роль: discord.Role,
):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    me = interaction.guild.me if interaction.guild else None
    if me is None or роль >= me.top_role:
        await interaction.response.send_message(
            "Не могу снять эту роль: роль бота ниже целевой.",
            ephemeral=True,
        )
        return

    await участник.remove_roles(роль, reason=f"Снято админом {interaction.user}")
    await interaction.response.send_message(
        f"Роль {роль.mention} снята с {участник.mention}.",
        ephemeral=True,
    )


@bot.tree.command(name="ник", description="Изменить никнейм участнику (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(участник="Участник", новый_ник="Новый ник (пусто — сбросить)")
async def nick_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    новый_ник: str | None = None,
):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    try:
        await участник.edit(nick=новый_ник, reason=f"Изменено админом {interaction.user}")
    except discord.Forbidden:
        await interaction.response.send_message(
            "Не хватает прав для смены ника этому участнику.",
            ephemeral=True,
        )
        return

    msg = f"Ник {участник.mention} сброшен." if not новый_ник else f"Новый ник {участник.mention}: **{новый_ник}**."
    await interaction.response.send_message(msg, ephemeral=True)


# --- Модерация ---
@bot.tree.command(name="кик", description="Кикнуть участника с сервера (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(участник="Кого кикнуть", причина="Причина")
async def kick_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    причина: str = "Не указана",
):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    try:
        await участник.kick(reason=f"{причина} (админ: {interaction.user})")
    except discord.Forbidden:
        await interaction.response.send_message("Не удалось кикнуть участника (проверь права и иерархию ролей).", ephemeral=True)
        return

    await interaction.response.send_message(f"Участник **{участник}** кикнут. Причина: {причина}")


@bot.tree.command(name="бан", description="Забанить участника (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(участник="Кого забанить", причина="Причина", удалить_дней="Удалить сообщения за N дней (0-7)")
async def ban_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    причина: str = "Не указана",
    удалить_дней: int = 0,
):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    days = max(0, min(7, удалить_дней))
    try:
        await участник.ban(
            delete_message_days=days,
            reason=f"{причина} (админ: {interaction.user})",
        )
    except discord.Forbidden:
        await interaction.response.send_message("Не удалось забанить участника (проверь права и иерархию ролей).", ephemeral=True)
        return

    await interaction.response.send_message(f"Участник **{участник}** забанен. Причина: {причина}")


@bot.tree.command(name="мут", description="Выдать тайм-аут участнику (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(участник="Кого замутить", минуты="Длительность в минутах", причина="Причина")
async def mute_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    минуты: int,
    причина: str = "Не указана",
):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    if минуты < 1 or минуты > 40320:
        await interaction.response.send_message("Укажи длительность от 1 до 40320 минут (28 дней).", ephemeral=True)
        return

    until = discord.utils.utcnow() + datetime.timedelta(minutes=минуты)
    try:
        await участник.timeout(until, reason=f"{причина} (админ: {interaction.user})")
    except discord.Forbidden:
        await interaction.response.send_message("Не удалось выдать мут (проверь права и иерархию ролей).", ephemeral=True)
        return

    await interaction.response.send_message(
        f"{участник.mention} получил мут на **{минуты} мин.** Причина: {причина}"
    )


@bot.tree.command(name="размут", description="Снять тайм-аут с участника (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(участник="С кого снять мут")
async def unmute_cmd(interaction: discord.Interaction, участник: discord.Member):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    try:
        await участник.timeout(None, reason=f"Снято админом {interaction.user}")
    except discord.Forbidden:
        await interaction.response.send_message("Не удалось снять мут.", ephemeral=True)
        return

    await interaction.response.send_message(f"Мут с {участник.mention} снят.", ephemeral=True)


@bot.tree.command(name="пред", description="Выдать предупреждение в ЛС и чат (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(участник="Кому выдать пред", причина="Причина")
async def warn_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    причина: str = "Нарушение правил",
):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    dm_sent = False
    try:
        await участник.send(
            f"Тебе выдано предупреждение на сервере **{interaction.guild.name}**.\nПричина: {причина}"
        )
        dm_sent = True
    except discord.Forbidden:
        dm_sent = False

    status = "ЛС доставлено" if dm_sent else "ЛС закрыто"
    await interaction.response.send_message(
        f"Предупреждение для {участник.mention}: {причина} ({status})."
    )


# --- Каналы и чат ---
@bot.tree.command(name="очистка", description="Удалить последние сообщения (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(количество="Сколько сообщений удалить (1-100)")
async def clear_cmd(interaction: discord.Interaction, количество: int):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    if количество < 1 or количество > 100:
        await interaction.response.send_message("Укажи число от 1 до 100.", ephemeral=True)
        return

    channel = interaction.channel
    if not isinstance(channel, discord.TextChannel):
        await interaction.response.send_message("Команда работает только в текстовом канале.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)
    deleted = await channel.purge(limit=количество)
    await interaction.followup.send(f"Удалено сообщений: **{len(deleted)}**.", ephemeral=True)


@bot.tree.command(name="закрыть", description="Закрыть текущий канал для @everyone (только админ)")
@app_commands.default_permissions(administrator=True)
async def lock_cmd(interaction: discord.Interaction):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    channel = interaction.channel
    guild = interaction.guild
    if not isinstance(channel, discord.TextChannel) or guild is None:
        await interaction.response.send_message("Команда работает только в текстовом канале.", ephemeral=True)
        return

    await channel.set_permissions(guild.default_role, send_messages=False)
    await interaction.response.send_message(f"Канал {channel.mention} закрыт.")


@bot.tree.command(name="открыть", description="Открыть текущий канал для @everyone (только админ)")
@app_commands.default_permissions(administrator=True)
async def unlock_cmd(interaction: discord.Interaction):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    channel = interaction.channel
    guild = interaction.guild
    if not isinstance(channel, discord.TextChannel) or guild is None:
        await interaction.response.send_message("Команда работает только в текстовом канале.", ephemeral=True)
        return

    await channel.set_permissions(guild.default_role, send_messages=None)
    await interaction.response.send_message(f"Канал {channel.mention} открыт.")


@bot.tree.command(name="медленный", description="Задать slowmode в секундах (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(секунды="Задержка 0-21600 (0 чтобы выключить)")
async def slowmode_cmd(interaction: discord.Interaction, секунды: int):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    channel = interaction.channel
    if not isinstance(channel, discord.TextChannel):
        await interaction.response.send_message("Команда работает только в текстовом канале.", ephemeral=True)
        return

    if секунды < 0 or секунды > 21600:
        await interaction.response.send_message("Укажи значение от 0 до 21600 секунд.", ephemeral=True)
        return

    await channel.edit(slowmode_delay=секунды)
    msg = "Медленный режим отключён." if секунды == 0 else f"Медленный режим: **{секунды} сек.**"
    await interaction.response.send_message(msg, ephemeral=True)


# --- Посты от имени бота ---
@bot.tree.command(name="объявление", description="Отправить embed-объявление (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(заголовок="Заголовок", текст="Текст", канал="Целевой канал")
async def announce_cmd(
    interaction: discord.Interaction,
    заголовок: str,
    текст: str,
    канал: discord.TextChannel | None = None,
):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    target = канал or interaction.channel
    if not isinstance(target, discord.TextChannel):
        await interaction.response.send_message("Выбери текстовый канал.", ephemeral=True)
        return

    embed = discord.Embed(
        title=заголовок,
        description=текст,
        color=discord.Color.blue(),
        timestamp=discord.utils.utcnow(),
    )
    embed.set_footer(text=f"ЭРА РП • {interaction.user.display_name}")
    await target.send(embed=embed)
    await interaction.response.send_message(f"Объявление отправлено в {target.mention}.", ephemeral=True)


@bot.tree.command(name="написать", description="Отправить текст от имени бота (только админ)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(текст="Сообщение", канал="Целевой канал")
async def say_cmd(
    interaction: discord.Interaction,
    текст: str,
    канал: discord.TextChannel | None = None,
):
    if not is_admin(interaction):
        await reject_not_admin(interaction)
        return

    target = канал or interaction.channel
    if not isinstance(target, discord.TextChannel):
        await interaction.response.send_message("Выбери текстовый канал.", ephemeral=True)
        return

    await target.send(текст)
    await interaction.response.send_message(f"Отправлено в {target.mention}.", ephemeral=True)


if __name__ == "__main__":
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("Не задана переменная окружения DISCORD_TOKEN")

    threading.Thread(target=run_web, daemon=True).start()
    bot.run(token)
