# Discord Invite Tracker Bot

## Overview

This is a Discord bot built with Python and discord.py that tracks server invitations and rewards users with roles based on their recruitment performance. The bot monitors invite usage, maintains persistent statistics, and automatically assigns milestone-based roles as users reach invitation thresholds. It's designed to gamify and incentivize community growth by recognizing active recruiters.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Bot Framework
- **Technology**: Python with discord.py library and commands extension
- **Bot Type**: Command-based Discord bot with event listeners
- **Command Prefix**: `!` (exclamation mark)
- **Rationale**: discord.py provides a robust, well-documented framework for Discord bot development with built-in command handling and event management

### Intent Configuration
- **Enabled Intents**: members, invites, guilds, message_content
- **Purpose**: These privileged intents allow the bot to:
  - Track member join/leave events
  - Monitor invite creation and usage
  - Access guild information
  - Read message content for commands
- **Consideration**: Requires enabling privileged intents in Discord Developer Portal

### Data Persistence
- **Storage Method**: Local JSON file (`invite_data.json`)
- **Data Structure**: Nested dictionary tracking guild-wise and user-wise invite counts
- **Rationale**: Simple file-based storage is sufficient for bot-scale data; no complex queries needed
- **Trade-offs**: 
  - Pros: Simple, no external dependencies, easy to backup
  - Cons: Not suitable for high-scale deployments, no concurrent write protection
- **Alternative Considered**: Database solutions (SQLite, PostgreSQL) would be better for multi-server production deployments

### Invite Tracking System
- **In-Memory Cache**: `invites` dictionary stores current invite states per guild
- **Persistent Storage**: `user_invites` dictionary tracks historical invite counts
- **Tracking Method**: Compares invite usage before/after member joins to identify which invite was used
- **Design Pattern**: Cache-aside pattern with periodic synchronization

### Role Reward System
- **Progressive Thresholds**: 5-tier milestone system (1, 5, 10, 25, 50 invites)
- **Role Names**: 
  1. Inviter (1 invite)
  2. Recruiter (5 invites)
  3. Ambassador (10 invites)
  4. Elite Recruiter (25 invites)
  5. Legendary Inviter (50 invites)
- **Automation**: Roles are automatically assigned when users reach thresholds
- **Assumption**: Roles must be pre-created in Discord server with exact names matching the configuration

### Error Handling Strategy
- **File Operations**: Checks for file existence before loading
- **Initialization**: Creates empty data structures if no saved data exists
- **Missing Implementation**: Error handling for Discord API failures, role assignment errors, and permission issues should be added

### Data Model
```
user_invites = {
  "guild_id": {
    "user_id": invite_count
  }
}

invites = {
  guild_id: {
    "invite_code": invite_object
  }
}
```

## External Dependencies

### Discord API
- **Library**: discord.py (imported as `discord` and `discord.ext.commands`)
- **Purpose**: Core bot functionality, event handling, and Discord API interaction
- **Key Features Used**: 
  - Bot commands framework
  - Member/invite event listeners
  - Role management
  - Guild invite fetching

### Python Standard Library
- **json**: Data serialization for persistent storage
- **os**: File system operations
- **datetime**: Timestamp tracking (imported but not actively used in provided code)

### Runtime Requirements
- **Python Version**: Compatible with discord.py (Python 3.8+)
- **Bot Token**: Requires Discord bot token (presumably loaded via environment variable)
- **Privileged Intents**: Must be enabled in Discord Developer Portal

### Missing Components
- **Bot Token Loading**: No visible token/authentication mechanism in provided code
- **Bot Run Command**: Missing `bot.run()` statement to start the bot
- **Event Handlers**: Core event handlers (on_member_join, on_invite_create, etc.) are not present in the provided code snippet