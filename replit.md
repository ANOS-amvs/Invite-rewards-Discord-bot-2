# Discord Invite Tracker Bot

## Overview

This is a Discord bot built with Python and discord.py that tracks server invitations and rewards users with roles based on their recruitment performance. The bot monitors invite usage, maintains persistent statistics, and automatically assigns milestone-based roles as users reach invitation thresholds. It's designed to gamify and incentivize community growth by recognizing active recruiters.

**Latest Update (October 7, 2025)**: 
- Fixed critical bug in member removal tracking (list iteration issue)
- Added customizable channel logging system with separate invite log and welcome message channels
- Implemented new channel configuration commands (!setinvitelog, !setwelcome, !channelconfig)
- Enhanced error handling for channel messaging with permission checks
- All logs and welcome messages now use rich embeds with timestamps
- **Added full slash command support** - All bot commands are now available as slash commands (/)
- **Added basic bot commands** - ping, help, botinfo, serverinfo for better user experience
- Bot now supports both prefix commands (!) and slash commands (/) for maximum compatibility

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
- **Storage Method**: Local JSON files
  - `invite_data.json`: User invite counts and invited user history
  - `rewards_data.json`: Custom role reward configurations per guild
  - `channel_config.json`: Customizable channel settings for invite logs and welcome messages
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
- **Customizable Thresholds**: Administrators can set custom invite counts and roles per guild
- **Default Thresholds**: 5-tier milestone system (1, 5, 10, 25, 50 invites) used when no custom rewards are set
- **Default Role Names**: 
  1. Inviter (1 invite)
  2. Recruiter (5 invites)
  3. Ambassador (10 invites)
  4. Elite Recruiter (25 invites)
  5. Legendary Inviter (50 invites)
- **Automation**: Roles are automatically assigned/removed when users reach or drop below thresholds
- **Commands**: 
  - `!addreward <invites> <@role>`: Add a custom role reward
  - `!removereward <@role>`: Remove a role from rewards
  - `!listrewards`: List all current rewards
  - `!clearrewards`: Reset to default rewards

### Channel Configuration System
- **Customizable Channels**: Administrators can set separate channels for different message types
- **Invite Log Channel**: Detailed logs of who invited whom, with timestamps and member IDs
- **Welcome Channel**: Welcome messages displayed when new members join
- **Configuration Storage**: Channel IDs stored per guild in `channel_config.json`
- **Fallback Behavior**: If channels are not configured, no messages are sent (silent mode)
- **Commands**:
  - `!setinvitelog #channel`: Set the channel for invite logs
  - `!setwelcome #channel`: Set the channel for welcome messages
  - `!channelconfig`: View current channel configuration

### Error Handling Strategy
- **File Operations**: Checks for file existence before loading
- **Initialization**: Creates empty data structures if no saved data exists
- **Permission Errors**: Gracefully handles missing "Manage Server" permission with warning messages
- **Discord API Failures**: Wrapped critical API calls in try/except blocks to prevent crashes
- **Channel Messaging**: Try/catch blocks around all channel.send() operations to handle permission errors
- **List Iteration Safety**: Fixed bug where list modification during iteration could cause crashes

### User Interface
- **Message Format**: All bot responses use Discord embeds for rich, visually appealing messages
- **Embed Features**:
  - Color-coded messages (green for success, red for errors, gold for leaderboards, etc.)
  - Structured information with fields and formatting
  - Thumbnails for member join notifications
  - Medal emojis (🥇🥈🥉) for leaderboard top 3

### Deployment Configuration
- **Type**: VM (Reserved Virtual Machine) deployment for always-on operation
- **Runtime**: Python 3.11 with discord.py
- **Uptime**: Continuous 24/7 operation, never scales down to zero
- **Use Case**: Ideal for Discord bots that need to monitor events in real-time

### Data Model
```
user_invites = {
  "guild_id": {
    "user_id": {
      "count": invite_count,
      "invited_users": [
        {
          "user_id": str,
          "username": str,
          "joined_at": timestamp
        }
      ]
    }
  }
}

invites = {
  guild_id: {
    "invite_code": invite_object
  }
}

channel_config = {
  "guild_id": {
    "invite_log_channel": channel_id,
    "welcome_channel": channel_id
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

### Bot Commands Summary

#### Slash Commands (/)
The bot supports modern Discord slash commands for all functionality:

**📊 Invite Tracking (Everyone)**
- `/invites [member]` - Check invite count for yourself or another member
- `/leaderboard` - Display top 10 inviters

**🎖️ Role Management (Admin Only)**
- `/setroles` - Create default invite reward roles
- `/updateall` - Update roles for all members based on current invite counts
- `/addreward <invites> <role>` - Add custom reward role
- `/removereward <role>` - Remove reward role
- `/listrewards` - List all current rewards
- `/clearrewards` - Reset to default rewards

**📢 Channel Configuration (Admin Only)**
- `/setinvitelog <channel>` - Set invite log channel
- `/setwelcome <channel>` - Set welcome message channel
- `/channelconfig` - View current channel configuration

**ℹ️ Bot Information (Admin Only)**
- `/ping` - Check bot latency
- `/help` - Show all available commands
- `/botinfo` - Display bot information
- `/serverinfo` - Display server information

#### Prefix Commands (!)
All commands are also available with the `!` prefix for backwards compatibility:
- `!invites [@member]`, `!leaderboard`, `!setroles`, `!updateall`
- `!addreward`, `!removereward`, `!listrewards`, `!clearrewards`
- `!setinvitelog`, `!setwelcome`, `!channelconfig`