import { View, div } from "gpui-kit";
import { h_flex, Input, InputState, ScrollHandle, v_flex } from "gpui-base";
import { appHome, closeOverlay, exec, home, notify, props, run, spaces, theme } from "herdr";

const ROW_HEIGHT = 32;
const VISIBLE_ROWS = 10;

export default class MoveTab extends View {
  init(_props, cx) {
    const active = spaces().find((space) => space.active);
    this.source = active?.id;
    this.tab = active?.tabs.find((tab) => tab.active);
    this.focus = cx.focus_handle();
    this.focus.focus();
    this.scroll = ScrollHandle.new();
    this.search = InputState.new({ placeholder: "Search spaces…" });
    this.query = "";
    this.index = 0;
    this.busy = false;
    this.error = "";
    this.search.on("change", (_event, cx) => {
      this.query = this.search.value().trim().toLowerCase();
      this.index = 0;
      this.scroll.scroll_to_item(0);
      cx.notify();
    });
    this.search.on("submit", (_event, cx) => {
      const matches = this.matches();
      this.move(matches[this.selectedIndex(matches)], cx);
    });
    if (this.destinations().length) this.search.focus();
  }

  destinations() {
    const all = spaces();
    const source = all.find((space) => space.id === this.source && space.tabs.some((tab) => tab.id === this.tab?.id));
    return source?.machine === null && source.tabs.length > 1
      ? all.filter((space) => space.machine === null && space.id !== source.id)
      : [];
  }

  matches(destinations = this.destinations()) {
    return destinations.filter((space) => space.name.toLowerCase().includes(this.query));
  }

  selectedIndex(matches) {
    return Math.min(this.index, Math.max(0, matches.length - 1));
  }

  move(destination, cx) {
    if (!destination || this.busy) return;
    this.busy = true;
    this.error = "";
    cx.notify();
    const tab = this.tab.id;
    const overlay = props().overlay;
    cx.spawn(async (cx) => {
      try {
        const reply = await exec("/usr/bin/python3", [
          `${appHome()}/mods/herdr-tab-move/move.py`,
          this.source, tab, destination.id, "--home", home(),
        ], { timeout: 60_000 });
        if (reply.code !== 0) throw new Error(reply.stderr.trim() || "The move helper failed.");
        const { warning } = JSON.parse(reply.stdout);
        for (let i = 0; i < 40; i++) {
          if (spaces().find((space) => space.id === destination.id)?.tabs.some((item) => item.id === tab)) {
            closeOverlay(overlay);
            run("tab.select", { id: tab });
            if (warning) notify({ title: "Tab moved", body: warning, level: "warning" });
            return;
          }
          await cx.sleep(100);
        }
        closeOverlay(overlay);
        notify({ title: "Tab moved", body: ["Herdr hasn’t refreshed the layout yet.", warning].filter(Boolean).join(" "), level: "warning" });
      } catch (error) {
        this.busy = false;
        this.error = error.message || String(error);
        if (this.destinations().length) this.search.focus();
        cx.notify();
      }
    });
  }

  render() {
    const t = theme();
    const destinations = this.destinations();
    const matches = this.matches(destinations);
    const selected = this.selectedIndex(matches);
    return v_flex().id("move-tab").track_focus(this.focus)
      .w_full().min_h(0).gap(8).p(16).bg(t.popover).text_color(t.foreground)
      .on_key_down((event, cx) => {
        if (event.key === "escape") {
          if (!this.busy) closeOverlay(props().overlay);
        } else if (!this.busy && matches.length && (event.key === "up" || event.key === "down")) {
          const step = event.key === "down" ? 1 : matches.length - 1;
          this.index = (selected + step) % matches.length;
          this.scroll.scroll_to_item(this.index);
        } else if (event.key === "enter") this.move(matches[selected], cx);
        else return;
        cx.stop_propagation();
        cx.notify();
      })
      .child(div().font_semibold().child(this.tab ? `Move tab: ${this.tab.name}` : "Move tab to space"))
      .when(this.busy, el => el.child(div().text_color(t.muted).child("Moving tab…")))
      .when(Boolean(this.error), el => el.child(div().text_color(t.blocked).child(this.error)))
      .when(!this.busy && !destinations.length, el => el.child(div().text_color(t.muted)
        .child("Select a tab in a local space with at least two tabs and another local space.")))
      .when(!this.busy && destinations.length > 0, el => el
        .child(Input.new(this.search).h(36).flex_none().px(10).rounded(8)
          .border_1().border_color(t.accent).bg(t.background).text_color(t.foreground))
        .when(!matches.length, el => el.child(div().text_color(t.muted).child("No matching spaces.")))
        .when(matches.length > 0, el => el.child(v_flex()
          .id("destinations").h(Math.min(matches.length, VISIBLE_ROWS) * ROW_HEIGHT)
          .min_h(0).overflow_y_scroll().track_scroll(this.scroll)
          .children(matches.map((space, i) => h_flex().id(`destination-${space.id}`)
            .h(ROW_HEIGHT).flex_none().items_center().px(8).rounded(6)
            .when(i === selected, row => row.bg(t.selected))
            .hover(row => row.bg(t.hover)).on_click((_e, cx) => this.move(space, cx))
            .child(div().truncate().child(space.name)))))));
  }
}
