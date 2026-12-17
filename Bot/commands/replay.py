import discord
import asyncio
from discord.ext import commands
from discord import app_commands

from Scraper import scraper_replay
import chart_generator
import db
from logging_setup import get_logger

logger = get_logger("bot.commands.replay")

REPLAY_URL_TEMPLATE = "https://warthunder.com/en/tournament/replay/{match_id}"


class ReplayCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="replay", description="Fetch team rosters for a known replay/match ID")
    @app_commands.describe(match_id="The numeric match ID from the replay URL")
    @app_commands.checks.cooldown(1, 20.0, key=lambda i: i.user.id)
    async def replay(self, interaction: discord.Interaction, match_id: str):
        await interaction.response.defer()
        from Scraper import scraper_lock
        ahead = scraper_lock.queue_depth("replay")
        if ahead > 0:
            await interaction.followup.send(
                f"⏳ {ahead} scrape(s) ahead of you — roughly {ahead * 15}s wait."
            )
        scraper = scraper_replay.ReplaysScraper()

        try:
            result = await asyncio.to_thread(scraper.get_replay, match_id)

            embed = discord.Embed(
                title       = f"📋 Match Roster — {result.mission or match_id}",
                description = f"Team 1: {len(result.team_one)} players  ·  Team 2: {len(result.team_two)} players",
                colour      = discord.Colour.dark_gold(),
            )

            replay_url = REPLAY_URL_TEMPLATE.format(match_id=match_id)
            embed.add_field(name="🔗 Replay Link", value=replay_url, inline=False)
            embed.set_footer(text=f"Match ID: {match_id}")

            settings = db.get_settings_by_guild(interaction.guild_id)
            background_path = settings.get("aar_background") if settings else None

            card = chart_generator.build_replay_roster_card(
                mission       = result.mission or "Unknown mission",
                team_one_name = "Team 1",
                team_two_name = "Team 2",
                team_one      = [(m.username, m.account_id) for m in result.team_one],
                team_two      = [(m.username, m.account_id) for m in result.team_two],
                background_path = background_path,
            )
            embed.set_image(url="attachment://aar_card.png")

            await interaction.followup.send(embed=embed, file=card)

        except (LookupError, RuntimeError) as e:
            logger.error(f"/replay failed for '{match_id}': {e}", exc_info=True)
            await interaction.followup.send(f"❌ Error:\n```{e}```")
        finally:
            scraper.close()


async def setup(bot):
    await bot.add_cog(ReplayCommands(bot))