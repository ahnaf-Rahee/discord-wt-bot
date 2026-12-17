import discord
import asyncio
from discord.ext import commands
from discord import app_commands

from Scraper import Scraper_Player
from logging_setup import get_logger

logger = get_logger("bot.commands.player")

class PlayerCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="player_lookup", description="Lookup War Thunder player stats")
    @app_commands.checks.cooldown(1, 20.0, key=lambda i: i.user.id)
    async def player_lookup(self, interaction: discord.Interaction, player: str):
        await interaction.response.defer()
        from Scraper import scraper_lock
        ahead = scraper_lock.queue_depth("player")
        if ahead > 0:
            await interaction.followup.send(
                f"⏳ {ahead} scrape(s) ahead of you — roughly {ahead * 15}s wait."
            )
        try:
            data = await asyncio.to_thread(Scraper_Player.get_player_info, player)

            embed = discord.Embed(title=f"🛩️ {data.username}", description="War Thunder Player Statistics", color=discord.Color.blue())
            embed.add_field(name="🏆 Level", value=data.level, inline=True)
            embed.add_field(name="⚔️ Battles", value=f"{data.total_battles:,}", inline=True)
            embed.add_field(name="🥇 Victories", value=f"{data.total_victories:,}", inline=True)
            embed.add_field(name="📈 Win Rate", value=f"{data.win_rate:.2f}%", inline=True)

            if data.air_kills is not None:
                embed.add_field(name="✈️ Air Kills", value=f"{data.air_kills:,}", inline=True)
            if data.ground_kills is not None:
                embed.add_field(name="🪖 Ground Kills", value=f"{data.ground_kills:,}", inline=True)
            if data.naval_kills is not None:
                embed.add_field(name="🚢 Naval Kills", value=f"{data.naval_kills:,}", inline=True)

            embed.set_footer(text=f"Scraped at {data.scraped_at}")
            await interaction.followup.send(embed=embed)

        except Exception as e:
            await interaction.followup.send(f"❌ Error:\n```{e}```")


async def setup(bot):
    await bot.add_cog(PlayerCommands(bot))