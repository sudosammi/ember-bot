import discord
from discord.ext import commands
from core.database import get_guild_config

def is_actual_owner(member: discord.Member) -> bool:
    return member.id == member.guild.owner_id

def is_owner(member: discord.Member) -> bool:
    """True for Actual Server Owner OR users granted ?bypassember."""
    if member.id == member.guild.owner_id:
        return True
    cfg = get_guild_config(member.guild.id)
    return member.id in cfg.get("ember_bypass", [])

def ember_perm(cmd_key: str, admin_only: bool = False, console_only: bool = False):
    """
    - admin_only=True: Strictly Actual Server Owner ONLY (Ember system/whitelist controls).
    - admin_only=False: Actual Server Owner + ?bypassember users get automatic access to ALL operational commands.
    - Other users need a role whitelisted via ?permaccess.
    """
    async def predicate(ctx: commands.Context) -> bool:
        if ctx.guild is None or not isinstance(ctx.author, discord.Member):
            return False

        cfg = get_guild_config(ctx.guild.id)
        if console_only:
            console_id = cfg.get("console_channel_id")
            if not console_id or ctx.channel.id != console_id:
                return False

        if admin_only:
            return is_actual_owner(ctx.author)

        if is_owner(ctx.author):
            return True

        allowed_roles = cfg.get("cmd_whitelist", {}).get(cmd_key, [])
        user_role_ids = {r.id for r in ctx.author.roles}
        return any(rid in user_role_ids for rid in allowed_roles)

    return commands.check(predicate)

def check_target_immunity(ctx: commands.Context, target: discord.Member, action: str) -> str | None:
    if target.id == ctx.guild.owner_id:
        return "❌ Cannot moderate the server owner."
    if target.top_role >= ctx.guild.me.top_role:
        return "❌ Target's top role is equal or higher than Ember's role."
    if not is_owner(ctx.author) and target.top_role >= ctx.author.top_role:
        return "❌ Target has an equal or higher role than you."

    cfg = get_guild_config(ctx.guild.id)
    if target.id in cfg.get("ember_bypass", []):
        return f"🛡️ **{target.name}** is protected by **Ember Bypass (`?bypassember`)**."

    imm = cfg.get("immunity", {})
    uid = target.id

    if uid in imm.get("mod", []):
        return f"🛡️ **{target.name}** is protected by **Mod Bypass (`?modwl`)**."
    if action in ("ban", "mute", "kick") and uid in imm.get(action, []):
        return f"🛡️ **{target.name}** is protected by **`?{action}wl`**."

    return None
