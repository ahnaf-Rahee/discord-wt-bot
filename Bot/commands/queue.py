import discord
from discord.ext import commands
from discord import app_commands

from logging_setup import get_logger

logger = get_logger("bot.commands.queue")

QUEUE_DURATION_SECONDS = 3 * 60 * 60  # 3 hours


class QueueView(discord.ui.View):
    def __init__(self, host: discord.Member):
        super().__init__(timeout=QUEUE_DURATION_SECONDS)
        self.host = host
        self.members: list[discord.Member] = []
        self.message: discord.Message | None = None

    def build_embed(self, closed: bool = False) -> discord.Embed:
        embed = discord.Embed(
            title       = "🎮 Match Queue" if not closed else "🎮 Match Queue (Closed)",
            description = "Tap Join to sign up for this session." if not closed else "This queue has closed.",
            colour      = discord.Colour.blurple() if not closed else discord.Colour.dark_grey(),
        )

        if self.members:
            names = "\n".join(f"{i+1}. {m.mention}" for i, m in enumerate(self.members))
        else:
            names = "No one has joined yet."

        embed.add_field(name=f"Players ({len(self.members)})", value=names, inline=False)
        embed.set_footer(text=f"Started by {self.host.display_name}  ·  Auto-closes after 3 hours")
        return embed

    @discord.ui.button(label="Join", style=discord.ButtonStyle.green, emoji="✅")
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user in self.members:
            await interaction.response.send_message("You're already in the queue.", ephemeral=True)
            return

        self.members.append(interaction.user)
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Leave", style=discord.ButtonStyle.red, emoji="❌")
    async def leave(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user not in self.members:
            await interaction.response.send_message("You're not in the queue.", ephemeral=True)
            return

        self.members.remove(interaction.user)
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_timeout(self):
        # Called automatically by discord.py once QUEUE_DURATION_SECONDS elapses.
        for child in self.children:
            child.disabled = True

        if self.message is not None:
            try:
                await self.message.edit(embed=self.build_embed(closed=True), view=self)
            except discord.HTTPException as e:
                logger.error(f"Failed to close queue message: {e}")


class QueueCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="queue", description="Start a match queue for this session")
    async def queue(self, interaction: discord.Interaction):
        view = QueueView(host=interaction.user)
        embed = view.build_embed()

        await interaction.response.send_message(embed=embed, view=view)
        view.message = await interaction.original_response()


async def setup(bot):
    await bot.add_cog(QueueCommands(bot))