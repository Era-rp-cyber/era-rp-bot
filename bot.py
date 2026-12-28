import datetime
import os
import threading
from typing import Optional

import discord
from discord import app_commands
from flask import Flask

app = Flask(__name__)


@app.get("/")
def healthcheck():
    return "Bot is alive!", 200


def run_web() -> None:
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)


ALLOWED_USER_IDS = {
    1290249576363859990,
}

ALLOWED_ROLE_IDS = {
    1446069666261491843,
    1446069702827565137,
}

ALLOWED_ROLE_KEYWORDS = (
    "админ",
    "модератор",
    "куратор",
    "руковод",
    "admin",
)


def is_admin(interaction: discord.Interaction) -> bool:
    if interaction.user.id in ALLOWED_USER_IDS:
        return True
    if isinstance(interaction.user, discord.Member):
        if interaction.user.guild_permissions.administrator:
            return True
        for role in interaction.user.roles:
            if role.id in ALLOWED_ROLE_IDS:
                return True
            if any(k in role.name.lower() for k in ALLOWED_ROLE_KEYWORDS):
                return True
    return False


async def deny(interaction: discord.Interaction) -> None:
    msg = "Эта команда доступна только администрации ЭРА РП."
    if interaction.response.is_done():
        await interaction.followup.send(msg, ephemeral=True)
    else:
        await interaction.response.send_message(msg, ephemeral=True)


intents = discord.Intents.default()
intents.members = True


class EraBot(discord.Client):
    def __init__(self) -> None:
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        try:
            await self.tree.sync()
        except Exception as exc:
            print(f"[WARN] tree.sync failed: {exc}", flush=True)


bot = EraBot()


@bot.event
async def on_ready() -> None:
    if bot.user:
        print(f"Logged in as {bot.user} (ID: {bot.user.id})", flush=True)


@bot.tree.command(name="инфо", description="Информация о сервере ЭРА РП")
async def info_cmd(interaction: discord.Interaction) -> None:
    guild = interaction.guild
    if guild is None:
        await interaction.response.send_message("Команда работает только на сервере.", ephemeral=True)
        return
    emb = discord.Embed(title=f"Информация о {guild.name}", color=discord.Color.blurple())
    emb.add_field(name="Участников", value=str(guild.member_count or 0), inline=True)
    emb.add_field(name="Каналов", value=str(len(guild.channels)), inline=True)
    emb.add_field(name="Ролей", value=str(max(len(guild.roles) - 1, 0)), inline=True)
    await interaction.response.send_message(embed=emb, ephemeral=True)


@bot.tree.command(name="выдать_роль", description="Выдать роль участнику")
@app_commands.describe(участник="Участник", роль="Роль")
async def give_role_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    роль: discord.Role,
) -> None:
    if not is_admin(interaction) or interaction.guild is None:
        await deny(interaction)
        return
    if роль >= interaction.guild.me.top_role:
        await interaction.response.send_message("Роль выше роли бота.", ephemeral=True)
        return
    await участник.add_roles(роль, reason=f"By {interaction.user}")
    await interaction.response.send_message(f"Выдана роль {роль.mention}.", ephemeral=True)


@bot.tree.command(name="снять_роль", description="Снять роль у участника")
@app_commands.describe(участник="Участник", роль="Роль")
async def remove_role_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    роль: discord.Role,
) -> None:
    if not is_admin(interaction) or interaction.guild is None:
        await deny(interaction)
        return
    if роль >= interaction.guild.me.top_role:
        await interaction.response.send_message("Роль выше роли бота.", ephemeral=True)
        return
    await участник.remove_roles(роль, reason=f"By {interaction.user}")
    await interaction.response.send_message(f"Снята роль {роль.mention}.", ephemeral=True)


@bot.tree.command(name="ник", description="Изменить ник участника")
@app_commands.describe(участник="Участник", новый_ник="Новый ник")
async def nick_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    новый_ник: Optional[str] = None,
) -> None:
    if not is_admin(interaction) or interaction.guild is None:
        await deny(interaction)
        return
    if участник.top_role >= interaction.guild.me.top_role:
        await interaction.response.send_message("Нельзя изменить ник этому участнику.", ephemeral=True)
        return
    await участник.edit(nick=новый_ник, reason=f"By {interaction.user}")
    await interaction.response.send_message("Ник обновлён.", ephemeral=True)


@bot.tree.command(name="кик", description="Кикнуть участника")
@app_commands.describe(участник="Участник", причина="Причина")
async def kick_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    причина: str = "Не указана",
) -> None:
    if not is_admin(interaction) or interaction.guild is None:
        await deny(interaction)
        return
    await участник.kick(reason=f"{причина} | By {interaction.user}")
    await interaction.response.send_message(f"Участник {участник} кикнут.", ephemeral=True)


@bot.tree.command(name="бан", description="Забанить участника")
@app_commands.describe(участник="Участник", причина="Причина")
async def ban_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    причина: str = "Не указана",
) -> None:
    if not is_admin(interaction) or interaction.guild is None:
        await deny(interaction)
        return
    await участник.ban(reason=f"{причина} | By {interaction.user}")
    await interaction.response.send_message(f"Участник {участник} забанен.", ephemeral=True)


@bot.tree.command(name="мут", description="Выдать таймаут участнику")
@app_commands.describe(участник="Участник", минут="Минуты", причина="Причина")
async def mute_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    минут: int,
    причина: str = "Нарушение правил",
) -> None:
    if not is_admin(interaction) or interaction.guild is None:
        await deny(interaction)
        return
    until = discord.utils.utcnow() + datetime.timedelta(minutes=max(1, минут))
    await участник.timeout(until, reason=f"{причина} | By {interaction.user}")
    await interaction.response.send_message(f"Мут выдан на {минут} мин.", ephemeral=True)


@bot.tree.command(name="размут", description="Снять таймаут с участника")
@app_commands.describe(участник="Участник")
async def unmute_cmd(interaction: discord.Interaction, участник: discord.Member) -> None:
    if not is_admin(interaction):
        await deny(interaction)
        return
    await участник.timeout(None, reason=f"By {interaction.user}")
    await interaction.response.send_message("Мут снят.", ephemeral=True)


@bot.tree.command(name="очистить", description="Удалить сообщения в канале")
@app_commands.describe(количество="Количество (1-100)")
async def clear_cmd(interaction: discord.Interaction, количество: int) -> None:
    if not is_admin(interaction) or not isinstance(interaction.channel, discord.TextChannel):
        await deny(interaction)
        return
    limit = max(1, min(100, количество))
    deleted = await interaction.channel.purge(limit=limit)
    await interaction.response.send_message(f"Удалено сообщений: {len(deleted)}.", ephemeral=True)


@bot.tree.command(name="пинг", description="Проверка задержки бота")
async def ping_cmd(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(f"Понг: {round(bot.latency * 1000)} мс", ephemeral=True)


def main() -> None:
    token = (os.getenv("DISCORD_TOKEN") or "").strip()
    if not token:
        raise RuntimeError("DISCORD_TOKEN is missing or empty")
    print(f"TOKEN_LEN={len(token)}", flush=True)
    threading.Thread(target=run_web, daemon=True).start()
    bot.run(token)


if __name__ == "__main__":
    main()
