import discord
import asyncio
from discord.ext import commands
from discord import app_commands

from Scraper import Scraper_Squadron
from logging_setup import get_logger

logger = get_logger("bot.commands.squadron")

class SquadronCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="squadron_lookup", description="Lookup War Thunder squadron info")
    @app_commands.checks.cooldown(1, 20.0, key=lambda i: i.user.id)
    async def squadron_lookup(self, interaction: discord.Interaction, squadron: str):
        await interaction.response.defer()
        from Scraper import scraper_lock
        ahead = scraper_lock.queue_depth("squadron")
        if ahead > 0:
            await interaction.followup.send(
                f"⏳ {ahead} scrape(s) ahead of you — roughly {ahead * 15}s wait."
            )
        try:
            data = await asyncio.to_thread(Scraper_Squadron.get_squadron_info, squadron)

            embed = discord.Embed(title=f"🛡️ {data.name}", description="War Thunder Squadron Information", color=discord.Color.green())
            embed.add_field(name="🏷️ Tag", value=data.tag, inline=True)
            embed.add_field(name="👥 Members", value=data.member_count, inline=True)
            embed.add_field(name="🏆 Clan Rating", value=f"{data.clan_rating:,}", inline=True)
            embed.add_field(name="⚡ Activity", value=f"{data.activity:,}", inline=True)
            embed.add_field(name="🪖 Ground Kills", value=f"{data.ground_kills:,}", inline=True)
            embed.add_field(name="✈️ Air Kills", value=f"{data.air_kills:,}", inline=True)
            embed.add_field(name="💀 Deaths", value=f"{data.deaths:,}", inline=True)
            embed.add_field(name="🕒 Flight Time", value=f"{data.flight_time}", inline=True)
            embed.add_field(name="🌐 Profile URL", value=data.profile_url, inline=False)

            embed.set_footer(text=f"Scraped at {data.scraped_at}")
            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"Squadron scrape failed for '{squadron}': {e}", exc_info=True)
            await interaction.followup.send(f"❌ Error:\n```{e}```")


async def setup(bot):
    await bot.add_cog(SquadronCommands(bot))