import discord
from discord.ext import commands
from core.database import get_guild_config
from core.checks import ember_perm

class ManualStatusCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="embermanual", aliases=["embercmd"])
    @ember_perm("embermanual", console_only=True)
    async def ember_manual(self, ctx: commands.Context):
        embed = discord.Embed(
            title="📖 Ember v1.2.15 Command Manual (`?` Prefix)",
            description="All commands run inside `#ember-console` only. Unauthorized users are silently ignored.",
            color=discord.Color.orange()
        )
        embed.add_field(
            name="🔐 Admin Whitelists & Shields (Admin Only)",
            value=(
                "• `?permaccess <cmd> <@role>` — Grant role access to a command\n"
                "• `?permrevoke <cmd> <@role>` — Revoke role access\n"
                "• `?permlist` — View all role whitelists\n"
                "• `?banwl @user` / `?mutewl @user` / `?kickwl @user` — Specific immunity\n"
                "• `?modwl @user` — Full mod bypass shield (`?unmodwl` to remove)\n"
                "• `?reset` — 3-step `y/n` factory reset of all bot settings"
            ),
            inline=False
        )
        embed.add_field(
            name="🔨 Moderation",
            value=(
                "• `?mute @user <mins> [reason]` / `?unmute @user`\n"
                "• `?kick @user [reason]` / `?ban @user [reason]` / `?unban <id>`\n"
                "• `?warn @user <reason>` / `?warnings @user`\n"
                "• `?purge <1-100> [#channel]` / `?purge all [#channel]` *(Admin Only)*"
            ),
            inline=False
        )
        embed.add_field(
            name="⚙️ Channels, Voice & Roles",
            value=(
                "• `?lockchannel #ch` / `?unlockchannel #ch`\n"
                "• `?lockvc #vc` / `?unlockvc #vc` / `?setonlylistenvc #vc`\n"
                "• `?wlchannel #ch @role` / `?unwlchannel #ch @role`\n"
                "• `?mediachannel #ch` / `?slowmode #ch <sec>` / `?embed #ch`\n"
                "• `?autorole <human|bot> @role` / `?giverole` / `?removerole` / `?nick`\n"
                "• `?setvc #vc` / `?vcmanager @user`"
            ),
            inline=False
        )
        embed.add_field(
            name="🎫 Custom Tickets & Community",
            value=(
                "• `?setticket` — Interactive wizard (Custom buttons, messages, mentions & role swaps)\n"
                "• `?tickethistory @user` — View full ticket audit log for a user\n"
                "• `?setupintro #ch` — Deploy Intro Card button | `?emberstatus` — System health"
            ),
            inline=False
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="emberstatus")
    @ember_perm("emberstatus", console_only=True)
    async def ember_status(self, ctx: commands.Context):
        guild = ctx.guild
        cfg = get_guild_config(guild.id)

        try:
            import nacl
            nacl_ok = "✅"
        except ImportError:
            nacl_ok = "❌"

        try:
            import davey
            davey_ok = "✅"
        except ImportError:
            davey_ok = "❌"

        vc_id = cfg.get("verification_vc_id")
        if vc_id:
            if guild.voice_client and guild.voice_client.is_connected() and guild.voice_client.channel.id == vc_id:
                vc_status = f"🟢 Deafened in <#{vc_id}>"
            else:
                vc_status = f"🟡 Disconnected (<#{vc_id}>)"
        else:
            vc_status = "⚪ Not Set"

        ar = cfg.get("autoroles", {})
        embed = discord.Embed(title="📊 Ember v1.2.15 System Diagnostics", color=discord.Color.orange())
        embed.add_field(
            name="Core & Voice",
            value=(
                f"• **Latency:** `{round(self.bot.latency * 1000)}ms`\n"
                f"• **Voice Libs:** PyNaCl {nacl_ok} | Davey {davey_ok}\n"
                f"• **24/7 VC:** {vc_status}\n"
                f"• **Ticket Panels:** `{len(cfg.get('tickets', {}))}` | **Open Tickets:** `{len(cfg.get('active_tickets', {}))}`"
            ),
            inline=False
        )
        embed.add_field(
            name="Auto-Roles & Guards",
            value=(
                f"• **Human AutoRole:** {'<@&' + str(ar['human']) + '>' if ar.get('human') else '—'}\n"
                f"• **Bot AutoRole:** {'<@&' + str(ar['bot']) + '>' if ar.get('bot') else '—'}\n"
                f"• **Locked Channels:** `{len(cfg.get('locked_channels', []))}` | **Media-Only:** `{len(cfg.get('media_channels', []))}`"
            ),
            inline=False
        )
        await ctx.send(embed=embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(ManualStatusCog(bot))
