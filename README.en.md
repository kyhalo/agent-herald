# agent-herald

[简体中文](README.md) | English

A notification tool for AI agents. With a single command, an agent can show Windows desktop notifications, scheduled reminders and live progress, instead of rewriting notification code every time.

- **Instant notifications**: tell the user when a task finishes, fails or needs attention.
- **Scheduled reminders**: delivered by Windows even after the command exits; can be rescheduled or cancelled.
- **Live progress**: updates a progress bar in place without popping up again.
- **Custom look**: set the app name and icon, use one of six built-in status icons, or bring your own, including SVG.
- **Skill included**: tells agents when to notify and how to call the command.

Windows only for now; tested on Windows 11. Command output messages, help text and the Skill are in Chinese.

## Installation

Requires [uv](https://docs.astral.sh/uv/).

```powershell
# Install the command
uv tool install agent-herald

# Install the Skill (requires Node.js)
npx skills add kyhalo/agent-herald -g

# Register an identity: the app name and icon shown at the top of notifications
herald setup --source agent --name "AI Agent"
```

## Usage

`hrd` is short for `herald`; they work the same.

### Instant notifications

```powershell
herald send --title "Build finished" --body "Took 3 minutes" --icon success
```

### Live progress

```powershell
herald send --id build-1 --title "Building" --progress 0 --status "Preparing" --icon progress
herald update build-1 --progress 0.6 --status "Compiling"
herald send --id build-1 --title "Build finished" --icon success
```

Sending again with the same ID replaces the notification and pops it up again, which suits the final result. If several processes update the same notification, add `--state` to the first `send` so that updates started earlier do not overwrite newer progress.

### Scheduled reminders

```powershell
herald send --id meeting --title "Meeting" --in 10m --icon reminder
herald send --id report --title "Submit the weekly report" --at 2030-01-31T17:00
herald reschedule meeting --in 20m
herald list
herald cancel meeting
```

Scheduled notifications cannot have a progress bar. If the computer is off at the scheduled time and stays off for more than 5 minutes, the notification is lost.

### Icons

| Position | How to set it |
|---|---|
| Large icon to the left of the text | `send --icon`, can differ for each notification |
| Small icon at the top | `setup --icon`, belongs to the identity |

Built-in icons: `info`, `success`, `warning`, `error`, `progress` and `reminder`. You can also pass a path to an `.svg`, `.png`, `.jpg` or `.ico` file; use square images.

### Multiple identities

Different agents or purposes can have their own name and icon:

```powershell
herald setup --source build --name "Build Assistant" --icon D:/icons/build.svg
herald send --source build --title "Build finished"
herald remove --source build
```

Without `--source`, the identity `agent` is used.

## Output

Every command prints one line of JSON:

```json
{"ok": true, "result": "sent", "id": "build-1", "source": "agent"}
```

| Exit code | Meaning |
|---|---|
| `0` | Success |
| `1` | Failure; see `error` and `message` |
| `2` | Invalid arguments |

Run `herald <command> --help` for all options.

## Stored data

| Location | Content |
|---|---|
| `HKCU\Software\Classes\AppUserModelId\AgentHerald.*` | Name and icon of each identity |
| `%LOCALAPPDATA%\agent-herald` | Copies of icons, and update times when `--state` is used |

No administrator rights or background processes are needed. `herald remove --source <identity>` deletes this data and all notifications of that identity.

## Contributing

See [CONTRIBUTING.en.md](CONTRIBUTING.en.md) for development, commit conventions and releases.

## License

[MIT](LICENSE)
