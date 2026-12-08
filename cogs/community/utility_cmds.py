import time
import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config

class UtilityCmdsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return
        if message.content.strip().lower().startswith(("?afk", "/afk")):
            return

        cfg = get_guild_config(message.guild.id)
        afk_map = cfg.get("afk_users", {})
        uid_str = str(message.author.id)
        changed = False

        # 1. Remove AFK if the AFK user sends a message
        if uid_str in afk_map:
            del afk_map[uid_str]
            changed = True
            if isinstance(message.author, discord.Member) and message.author.display_name.startswith("[AFK] "):
                try:
                    await message.author.edit(nick=message.author.display_name[6:], reason="AFK removed")
                except (discord.Forbidden, discord.HTTPException):
                    pass
            await message.channel.send(f"👋 Welcome back **{message.author.name}**, your AFK has been removed.", delete_after=8)

        # 2. Notify if any mentioned user is currently AFK
        for mentioned in message.mentions:
            mid_str = str(mentioned.id)
            if mid_str in afk_map and mentioned.id != message.author.id:
                info = afk_map[mid_str]
                ts = info.get("since", int(time.time()))
                reason = info.get("reason", "AFK")
                await message.channel.send(
                    f"💤 **{mentioned.name}** is currently AFK (<t:{ts}:R>): **{reason}**",
                    delete_after=12
                )

        if changed:
            update_guild_config(message.guild.id, cfg)

    @commands.hybrid_command(name="afk", description="Set your AFK status with an optional reason")
    async def set_afk(self, ctx: commands.Context, *, reason: str = "AFK"):
        if ctx.guild is None or not isinstance(ctx.author, discord.Member):
            return

        cfg = get_guild_config(ctx.guild.id)
        cfg.setdefault("afk_users", {})[str(ctx.author.id)] = {
            "reason": reason[:150],
            "since": int(time.time())
        }
        update_guild_config(ctx.guild.id, cfg)

        if not ctx.author.display_name.startswith("[AFK] ") and len(ctx.author.display_name) <= 26:
            try:
                await ctx.author.edit(nick=f"[AFK] {ctx.author.display_name}", reason="User set AFK")
            except (discord.Forbidden, discord.HTTPException):
                pass

        await ctx.send(f"💤 **{ctx.author.name}** is now AFK: **{reason[:150]}**")

    @commands.hybrid_command(name="avatar", aliases=["av"], description="View a member's high-resolution avatar")
    async def view_avatar(self, ctx: commands.Context, member: discord.Member | None = None):
        target = member or ctx.author
        embed = discord.Embed(
            title=f"🖼️ Avatar — {target.name}",
            color=discord.Color.orange()
        )
        embed.set_image(url=target.display_avatar.with_size(1024).url)
        if target.avatar and target.guild_avatar and target.avatar.url != target.guild_avatar.url:
            embed.set_thumbnail(url=target.avatar.with_size(512).url)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="userinfo", aliases=["ui", "whois"], description="View detailed profile, roles, warnings & Ember status of a member")
    async def user_info(self, ctx: commands.Context, member: discord.Member | None = None):
        if ctx.guild is None:
            return
        target = member or ctx.author
        cfg = get_guild_config(ctx.guild.id)

        created_ts = int(target.created_at.timestamp())
        joined_ts = int(target.joined_at.timestamp()) if target.joined_at else None

        roles = [r.mention for r in reversed(target.roles) if not r.is_default()]
        roles_text = " ".join(roles[:15]) if roles else "None"
        if len(roles) > 15:
            roles_text += f" *(+{len(roles) - 15} more)*"

        warns_count = len(cfg.get("warnings", {}).get(str(target.id), []))
        tickets_count = len(cfg.get("ticket_history", {}).get(str(target.id), []))
        afk_info = cfg.get("afk_users", {}).get(str(target.id))

        if afk_info:
            afk_reason = afk_info.get("reason", "AFK")
            status_text = f"💤 AFK ({afk_reason})"
        else:
            status_text = str(target.status).title()

        joined_text = f"<t:{joined_ts}:R>" if joined_ts else "Unknown"

        shields = []
        if target.id == ctx.guild.owner_id:
            shields.append("👑 Server Owner")
        if target.id in cfg.get("ember_bypass", []):
            shields.append("⚡ Ember Bypass")
        imm = cfg.get("immunity", {})
        if target.id in imm.get("mod", []):
            shields.append("🛡️ Mod Bypass")
        else:
            for k, label in (("ban", "Ban WL"), ("mute", "Mute WL"), ("kick", "Kick WL")):
                if target.id in imm.get(k, []):
                    shields.append(f"🛡️ {label}")
        if target.id in cfg.get("ticket_editors", []):
            shields.append("🎫 Ticket Editor")

        embed = discord.Embed(
            title=f"👤 User Info — {target.display_name}",
            color=target.color if target.color.value != 0 else discord.Color.orange()
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(
            name="🪪 Identity & Timestamps",
            value=(
                f"• **Username:** `{target.name}` (`{target.id}`)\n"
                f"• **Account Created:** <t:{created_ts}:R>\n"
                f"• **Joined Server:** {joined_text}\n"
                f"• **Status:** {status_text}"
            ),
            inline=False
        )
        embed.add_field(
            name=f"🎭 Roles ({len(roles)})",
            value=roles_text,
            inline=False
        )
        embed.add_field(
            name="🔥 Ember Record & Shields",
            value=(
                f"• **Warnings:** `{warns_count}` | **Tickets:** `{tickets_count}`\n"
                f"• **Shields:** {', '.join(shields) if shields else 'None'}"
            ),
            inline=False
        )
        await ctx.send(embed=embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(UtilityCmdsCog(bot))
