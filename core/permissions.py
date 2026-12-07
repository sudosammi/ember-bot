import discord

async def apply_channel_rules(guild: discord.Guild, cfg: dict, ctype: str, channel: discord.abc.GuildChannel):
    applicant_role = guild.get_role(cfg["roles"]["applicant"]) if cfg["roles"].get("applicant") else None
    verified_role = guild.get_role(cfg["roles"]["verified"]) if cfg["roles"].get("verified") else None
    bot_role = guild.get_role(cfg["roles"]["bot"]) if cfg["roles"].get("bot") else None
    everyone = guild.default_role

    if ctype == "verification":
        await channel.set_permissions(
            everyone,
            view_channel=False,
            send_messages=False,
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False
        )
        if applicant_role:
            await channel.set_permissions(
                applicant_role,
                view_channel=True,
                send_messages=False,
                read_message_history=True,
                create_public_threads=False,
                create_private_threads=False,
                send_messages_in_threads=False
            )
        if verified_role:
            await channel.set_permissions(verified_role, view_channel=False)

    elif ctype == "verification_vc":
        await channel.set_permissions(everyone, view_channel=False, connect=False, speak=False)
        if applicant_role:
            await channel.set_permissions(applicant_role, view_channel=True, connect=True, speak=True)
        if verified_role:
            await channel.set_permissions(verified_role, view_channel=False, connect=False, speak=False)
        await channel.set_permissions(guild.me, view_channel=True, connect=True, speak=True, deafen_members=True)
        for uid in cfg.get("vc_managers", []):
            member = guild.get_member(int(uid))
            if member:
                await channel.set_permissions(member, view_channel=True, connect=True, speak=True, mute_members=True, move_members=True)

    elif ctype == "general":
        await channel.set_permissions(everyone, view_channel=False)
        if applicant_role:
            await channel.set_permissions(applicant_role, view_channel=False)
        if verified_role:
            await channel.set_permissions(verified_role, view_channel=True, send_messages=True, read_message_history=True)

    elif ctype == "only_media":
        await channel.set_permissions(everyone, view_channel=False)
        if verified_role:
            await channel.set_permissions(verified_role, view_channel=True, send_messages=True, attach_files=True, embed_links=True)

    elif ctype == "music_vc":
        await channel.set_permissions(everyone, view_channel=False, connect=False, speak=False)
        if verified_role:
            await channel.set_permissions(verified_role, view_channel=True, connect=True, speak=False, use_voice_activation=False)
        if bot_role:
            await channel.set_permissions(bot_role, view_channel=True, connect=True, speak=True)
        for member in guild.members:
            if member.bot:
                await channel.set_permissions(member, view_channel=True, connect=True, speak=True)

    elif ctype == "intro":
        await channel.set_permissions(
            everyone,
            view_channel=False,
            send_messages=False,
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False
        )
        if verified_role:
            await channel.set_permissions(
                verified_role,
                view_channel=True,
                send_messages=False,
                read_message_history=True,
                create_public_threads=False,
                create_private_threads=False,
                send_messages_in_threads=False
            )

    elif ctype == "information":
        await channel.set_permissions(
            everyone,
            view_channel=False,
            send_messages=False,
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False
        )
        if verified_role:
            await channel.set_permissions(
                verified_role,
                view_channel=True,
                send_messages=False,
                add_reactions=True,
                read_message_history=True,
                create_public_threads=False,
                create_private_threads=False,
                send_messages_in_threads=False
            )

    elif ctype == "rules":
        await channel.set_permissions(
            everyone,
            view_channel=True,
            send_messages=False,
            read_message_history=True,
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False
        )
