# Herdr Tab Move

[![CI](https://github.com/dmmatson/herdr-move-tab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dmmatson/herdr-move-tab/actions/workflows/ci.yml)

Started a shell or agent in the wrong space? This mod lets you move the whole tab without restarting anything. It’s for the [Herdr desktop app](https://github.com/herdrdev/herdr-app) on macOS.

## Install and use

Download or clone this repo, then run `./install.sh` from that folder. You’ll need `/usr/bin/python3` (included with Xcode Command Line Tools) and `hc` in `~/.local/bin` or on your `PATH`.

With the tab you want to move open, choose **Move tab to space** from Herdr’s command palette (<kbd>⌘</kbd><kbd>⇧</kbd><kbd>P</kbd>). Type to filter the spaces, then click a destination or use the arrow keys and Enter.

![The Move tab to space popup with a search field and example destinations](assets/move-tab-picker.png)

If the command doesn’t show up, quit and reopen Herdr. The installer puts the mod in Herdr’s config folder, so app updates normally leave it alone. To update the mod, pull or download the new version and run `./install.sh` again. To uninstall, delete the `herdr-tab-move` folder the installer prints.

## How it works

The mod updates [the layout document stored by Herdr Core](https://github.com/herdrdev/herdr-core/blob/v0.1.23/schema/README.md#documents). It doesn’t patch or rebuild the app. If the layout changes while you’re moving a tab, the mod asks you to try again instead of overwriting the newer layout. It updates terminal labels separately and warns you if those updates fail. A future change to Herdr’s layout format may require a mod update.

## Tests

```sh
python3 -m unittest discover -s tests
HERDR_TEST_HC="$HOME/.local/bin/hc" python3 -m unittest discover -s tests
```

The second command uses a separate Core session to check that a split tab keeps both running processes and gets the new space labels.

## License

[Apache License 2.0](LICENSE)
