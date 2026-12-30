# Android visual design guidelines

This guide describes the visual language the Android app already uses, so a
new screen looks like it belongs. It is a description of the current code,
not a new design: where the app does not follow a rule yet, that is said
plainly. The dark-first theme work in #171 turns these values into
`colors.xml` and style resources; until then the values live in the layout
files under `android/app/src/main/res/layout/` and in the default Android
theme. When you change a value here, change the layout in the same pull
request, and the other way round.

## Colour tokens

The session screen is dark by design: it sits on top of a live desktop, so
its chrome is black and translucent and never competes with the picture.
The main, pairing and settings screens use the default Android theme
today; they have no explicit background or text colours in their layouts.

| Token | Value today | Where it is used |
| --- | --- | --- |
| `background` (session) | `#000000` | `activity_session.xml` root and video area |
| `surface` (session bars) | `#B3000000` | session top bar (black at 70% opacity) |
| `surface` (keyboard bar) | `#99000000` | session keyboard bar (black at 60% opacity) |
| `surface` (stats overlay) | `#CCAA0000` | stats overlay background |
| `textPrimary` (session) | `#FFFFFF` | session labels, hint text and stats text |
| `textSecondary` (session) | `#888888` | session text-field hint (`textColorHint`) |
| `primary`, `danger`, main-screen colours | default theme | main, pairing and settings screens; no explicit values yet |

Rules:

- Do not add new hard-coded colours. Reuse a token above; if none fits,
  say so in the pull request so the token can be added once, in one place.
- Session chrome stays translucent black with white text. It must remain
  readable over both a bright and a dark desktop.
- Status is never shown by colour alone: pair it with a short text label
  (for example the connection state in the session top bar).
- Dark is the design target. A light variant does not exist yet; do not
  invent light values in a screen. When #171 lands, light values go in
  `values/colors.xml` and dark values in `values-night/colors.xml`, and
  this table gains a light column.

## Type sizes

Sizes in use today, in sp. Keep to this scale; do not add new sizes.

| Size | Use |
| --- | --- |
| 24 sp | Screen title on the main screen |
| 14 sp | Body text, field labels and button labels |
| 13 sp | Session control labels |
| 12 sp | Secondary text, hints and the stats overlay |
| 11 sp | Smallest captions only; avoid for anything the user must read |

- Use sp, never dp, for text, so system font scaling keeps working.
- One title per screen. Body text is 14 sp; anything smaller is secondary
  information the user can afford to miss.
- The stats overlay is 12 sp monospace-style data: short lines, no prose.

## Spacing

Spacing steps in use today, in dp: 4, 8, 12, 16 and 24.

- Screen padding is 16 dp on the main screen.
- Session bars use 8 dp padding; controls inside a bar are separated by
  4 dp to 8 dp so the bar stays compact over the desktop.
- Related fields sit 8 dp to 12 dp apart; a new group starts after
  16 dp to 24 dp. Prefer these steps over one-off margins.
- Do not use negative margins or absolute positions to line things up.

## Button hierarchy

- **Primary**: the one action the screen exists for, full width, at the
  end of the form. On the main screen this is **Connect**. One primary
  button per screen.
- **Secondary**: supporting actions next to or above the primary one,
  such as **Find laptop on this Wi-Fi**, **Scan QR code** and
  **Wake laptop**. They must not look more important than the primary
  action.
- **Compact**: the session control bar buttons (keyboard, mouse mode,
  quality, monitor, power, disconnect). Short labels, 13 sp, equal width
  in a row at the bottom of the screen so they stay in thumb reach.
- **Destructive**: power actions (lock, sign out, sleep, restart) and
  disconnecting. They always ask for confirmation first and are never
  the primary button. Keep them visually separate from safe actions.

Disabled actions stay visible but dimmed, with the reason in nearby text
when it is not obvious; do not hide a button the user is looking for.

## Touch targets and one-thumb use

- Touch targets are at least 48 dp tall and 48 dp wide. The session
  control buttons are 40 dp tall today (`minHeight` in
  `activity_session.xml`); raising them to 48 dp is planned work, and new
  controls must not copy the 40 dp height.
- Session controls live in a bottom bar, reachable with one thumb while
  the other hand holds the phone in landscape. Frequent actions go at
  the ends of the bar; destructive actions do not sit next to frequent
  ones.
- Keep at least 4 dp between neighbouring targets so a tap cannot land
  on the wrong control.
- Every icon-only or symbol-only control needs a `contentDescription`
  with the same words a sighted user would use for it.

## Icons and text

- Labels are short, in sentence case, and say what happens: "Connect",
  "Wake laptop", "Find laptop on this Wi-Fi". No abbreviations, no
  trailing punctuation on buttons.
- Prefer a text label over an icon. Use an icon only where space is
  tight (session bar), and keep the label if it fits.
- Error text says what went wrong and what to do next, in one or two
  short sentences. It appears near the field or button it belongs to,
  not only in a toast.
- Numbers the user compares (quality, frame rate, bitrate) use the same
  units everywhere: fps and Mbps.

## Building a new screen from this guide

1. Start from the closest existing layout in
   `android/app/src/main/res/layout/` and copy its structure.
2. Use 16 dp screen padding, a 24 sp title, 14 sp body text and the
   spacing steps above.
3. Give the screen one primary button; make everything else secondary,
   compact or destructive as described above.
4. Check every target is at least 48 dp and reachable with one thumb,
   and every control has a label or a `contentDescription`.
5. Check the screen in dark mode and with the largest system font size;
   text must wrap, not clip.
