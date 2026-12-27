import os
import threading
import discord
from discord import app_commands
from flask import Flask

# --- Веб-сервер для бесплатных хостингов (keep-alive / healthcheck) ---
app = Flask(__name__)

@app.route("/")
def home():
    return "ERA RP bot is alive", 200

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

# --- Настройка Discord-бота ---
intents = discord.Intents.default()
intents.members = True

class EraBot(discord.Client):
    def __init__(self):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.tree.sync()

bot = EraBot()

@bot.event
async def on_ready():
    print(f"Бот запущен как {bot.user} (ID: {bot.user.id})")

@bot.tree.command(name="инфо", description="Информация о проекте ЭРА РП и сервере")
async def info_cmd(interaction: discord.Interaction):
    embed = discord.Embed(
        title="ЭРА РП • Информация о сервере",
        description=(
            "Официальный Discord-хаб проекта **ЭРА РП** (ФСБ, МВД, МЧС, ОПГ).\n"
            "Используй `/выдачароли` (для сотрудников с правом выдачи ролей), чтобы назначить роль участнику."
        ),
        color=0x3498DB,
    )
    guild = interaction.guild
    if guild:
        embed.add_field(name="Сервер", value=guild.name, inline=True)
        embed.add_field(name="Участников", value=str(guild.member_count or "—"), inline=True)
    embed.set_footer(text="ЭРА РП • Навигация и управление")
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="выдачароли", description="Выдать роль участнику сервера")
@app_commands.describe(участник="Кому выдать роль", роль="Какую роль выдать")
@app_commands.default_permissions(manage_roles=True)
async def give_role_cmd(
    interaction: discord.Interaction,
    участник: discord.Member,
    роль: discord.Role,
):
    if not interaction.guild or not interaction.guild.me:
        await interaction.response.send_message("Команда работает только на сервере.", ephemeral=True)
        return

    bot_member = interaction.guild.me
    if роль >= bot_member.top_role:
        await interaction.response.send_message(
            "Не могу выдать эту роль: она выше или равна моей высшей роли. Подними роль бота в настройках сервера.",
            ephemeral=True,
        )
        return

    if isinstance(interaction.user, discord.Member) and interaction.user != interaction.guild.owner:
        if роль >= interaction.user.top_role:
            await interaction.response.send_message(
                "Нельзя выдать роль выше или равную твоей собственной.",
                ephemeral=True,
            )
            return

    try:
        await участник.add_roles(роль, reason=f"Выдано через /выдачароли от {interaction.user}")
        await interaction.response.send_message(
            f"Роль {роль.mention} выдана участнику {участник.mention}."
        )
    except discord.Forbidden:
        await interaction.response.send_message(
            "Недостаточно прав для выдачи роли. Проверь права бота и порядок ролей.",
            ephemeral=True,
        )

if __name__ == "__main__":
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("Не задана переменная окружения DISCORD_TOKEN")
    threading.Thread(target=run_web, daemon=True).start()
    bot.run(token)
