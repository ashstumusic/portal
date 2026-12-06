# Accessibility patterns for ashstu.art

How each interactive part of the site is meant to work for keyboard, screen-reader, low-vision and motion-sensitive
visitors. Read this before adding or changing a component, and add to it when you do. The log of fixes that led to
these rules is in `a11y-audit.log`.

Automated scanning (axe) is run on the home page, both players, the menu and a lyric page at desktop and phone
sizes and must stay at zero issues. It only catches about half of real problems: the checks listed under
"Check by hand" at the end are part of every change.

## Ground rules

- Fix problems in the source. No third-party accessibility overlays or widgets.
- Every control is a real `<button>` or `<a>` with a name that says what it does.
- A control does from the keyboard exactly what its icon shows.
- State is never shown by colour alone: use text ("On"/"Off"), an outline, or an ARIA state as well.
- Nothing essential depends on motion, hover or a pointer.
- The `hidden` attribute always wins: no style may display an element that is marked hidden (a site-wide rule in
  `shared/system.css` enforces it).

## Components

### Skip link
- First thing in the page. "Skip to content" on the home page; "Skip to the song" on lyric pages.
- It must move keyboard focus to its target, not only scroll. Lyric pages have `<base href="/">`, so in-page links
  are handled by a small script that scrolls **and** focuses the target (`scripts/build_lyrics_pages.py`).
- While focused it is fixed to the screen (not the page top), so focusing it never scrolls the page.

### Toolbar
- A `<nav aria-label="Main navigation">`. The current section's link has `aria-current`; it is also outlined, not
  just recoloured.
- Streaming links open a new tab and say so (see "Links that open a new tab").

### Menu and settings (dialog)
- A native `<dialog>` opened with `showModal()`: the page behind is inert and Tab stays inside.
- Focus starts on the first section button (phones) or the first setting (wide screens). Never on a link that
  leaves the site.
- Escape or Close shuts it; focus returns to the button that opened it.
- On phones "Settings" is a fold: `<button aria-expanded aria-controls>`. The folded group uses the `hidden`
  attribute so it is out of the tab order.

### Settings switches
- `<button role="switch" aria-checked>`.
- Name = the setting's label (`aria-labelledby`); description = the line under it (`aria-describedby`).
  Announced as "Effects, switch, on. Haze, stars, the swimming duck, photo shuffles, confetti and fireworks."
- Enter or Space flips it; focus stays on the row. The visible "On"/"Off" is `aria-hidden` (the state comes from
  `aria-checked`).

### Search
- A combobox (`role="combobox"`, `aria-expanded`, `aria-controls`, `aria-activedescendant`) with a listbox of
  options. Arrow keys move, Enter opens, Escape clears then closes.
- The number of suggestions is announced politely after typing pauses ("3 suggestions", "0 suggestions").
- Choosing a song or a lyric from the toolbar field starts it in the mini player and moves focus to its Play/Pause
  button (focus is never left on nothing).

### Album cards
- Play button (first in the card's row): named "Play <album>" / "Pause <album>"; plays or pauses with Enter or Space.
- With a mouse or finger, a click anywhere on the card that isn't another of its buttons, links or its track list
  (the cover included) plays or pauses too. Pointing at the card lights Play up, so the card says what a click does.
  This is a convenience only: everything it does is also on the Play button.
- Streaming links sit in the card's availability line ("Listen on Apple Music, Spotify"), apart from the card's own
  actions (Play, Download).
- Tracklist button: visible text "10 tracks", spoken name "10 tracks on <album>", with `aria-expanded`.
- A release that isn't on streaming yet says so in a status line under its name ("Coming soon to streaming"), never
  in a button-shaped box: anything shaped like a button must do something when pressed.
- Each track: "Play <title>, track N"; its lyrics button "Show lyrics for <title>" with `aria-expanded`.
- The song in the player has `aria-current` on its row.

### Mini player
- A region labelled "Now playing".
- Main button: "Open full-screen player. Playing: <song>, from <album>" (updated with every song). Its cover image
  is decorative (`alt=""`) because the button already has a name.
- Seek bar: `role="slider"` with `aria-valuetext` such as "1:00 of 2:57". Arrows move 5 s, Page Up/Down 30 s,
  Home/End jump. The value is refreshed on load, play, pause, jump and every 15 s, but not while the bar has
  focus (a changing value there would be read over the music).
- While the bar is showing, the page keeps the strip under it clear when scrolling a focused control into view
  (`scroll-padding-bottom`), so focus is never hidden behind it.
- Closed from the keyboard, focus goes to the song that was playing (if its row is showing) or to that album's
  cover button, never to nothing. A mouse or touch close does not move focus or scroll.
- The toolbar's strip at the top is kept clear the same way (`scroll-padding-top` on the page), for tabbing back
  up. Section links take their offset from that too: do not add `scroll-margin-top` to sections as well.

### Full-screen player (dialog)
- `role="dialog" aria-modal="true"`, labelled "Now playing". Focus moves to "Close player" on opening and back
  to the opener on closing. Escape closes.
- The page behind is made inert once the player has finished opening.
- Cover image: `alt="Album cover: <album>"`.
- Lyrics: a list of buttons, one tab stop with arrow keys between lines (roving tabindex); the current line has
  `aria-current`. Lines are not announced as they change.

### Video viewer (dialog)
- `role="dialog" aria-modal="true"`; focus is kept inside; Escape closes and returns focus to the video's button.
- Left and Right arrows change video, except while the video itself has focus: there they belong to its own
  controls (skip back and forward).

### Loading and failure
- Song still arriving: the play buttons show a turning ring (still, with reduced motion) and carry `aria-busy`.
- Song failed: the message is shown in the bar and spoken; pressing Play tries again.
- Video failed: a message replaces the picture, is spoken, and offers a "Try again" button.

### Short and sideways screens
- Every dialog and the first screen must fit a phone held sideways (844 x 390, 667 x 375, 568 x 320) with nothing
  overlapping and every control reachable. Check these sizes when changing the players, the video viewer or the hero.

### Spoken messages (live regions)
- `#sr-status` (polite): which song has started. Must not interrupt.
- `#sr-announce` (assertive): errors only ("Couldn't load this song. Check your connection and try again.").
- The visible song title is **not** a live region (it used to double every announcement).

### Links that open a new tab
- Every `target="_blank"` link gets "(opens in a new tab)" added to its spoken name by `shared/kinetic.js`,
  including links drawn later by script.
- Two links with different destinations never share a name (the first-screen buttons add the release name).
- A control's spoken name contains its visible words, so voice-control users can say what they see (the email link
  is "Email Ash Stu: " followed by the address shown).

### Downloads
- Say the file type and size: "Download Press Kit (ZIP file, 33 MB)" (size measured at build time).

### Lyric pages
- The song's words are in the page's own HTML under its `<h1>`. While the interactive copy is open they are hidden
  from sight only (`.sr-only`), never from assistive technology.
- Printed, a lyric page is the song alone: title, credit, words, short address.

### Album pages
- `/albums/<album>/` is the whole site opened at one album. Its heading block (the page's only `<h1>`, the album's
  facts and a plain track list linking to each song's lyrics page) is hidden from sight at the owner's request but
  kept for screen readers and search engines; because it cannot be seen, its links are out of the Tab order. The
  skip link is "Skip to the album".
- `/videos/<video>/` is the same idea for a video: the page opens that video in the viewer (focus goes into the
  viewer, as for any opening of it) and rings its card; closing the viewer returns focus to that card. Its heading
  block and the video's words are in the HTML, out of sight, with their links out of the Tab order.
- Search also looks through the videos' transcripts (their caption files, fetched the first time search is used).
  A transcript line is tagged "Video" and opens that video at that line.
- On arrival the album is ringed for about four seconds. The ring is an outline, so it is never the only cue (the
  page has also scrolled to the album and opened it); it pulses only when motion is allowed and uses the system
  highlight colour in forced colours.

## System preferences

- **Reduced motion / Effects off:** all looping animation stops, including when the setting changes mid-visit.
  New animations need a rule under `prefers-reduced-motion: reduce` and under `.psy-calm`, strong enough to win.
  Animations driven from script (`shared/kinetic.js`, "stepped") are cancelled there when the styles drop them.
- **A song title too long for its row** scrolls sideways when motion is allowed. With motion off it must not be cut
  off: in the tracklist it wraps onto a second line; in the mini player it is plain text ending in "…" (the full
  title is in the button's name and in the full-screen player).
- **Forced colours (Windows Contrast Themes):** icons take the system text colour (`forced-color-adjust: auto` on
  `svg`); icons drawn as filled shapes or masks need `forced-color-adjust: none` with `ButtonText`; sliders get an
  outline and a `Highlight` fill; anything marked by colour gets an outline.
- **Reduced transparency:** glass panels fall back to a solid colour.
- **Zoom and text spacing:** no sideways scrolling or clipped labels at 200% and 400% zoom, or with the WCAG text
  spacing settings applied.

## Sizes and contrast

- Touch targets are 44px on touch screens (sliders are the exception: 24px minimum, because a taller hit strip
  would overlap the buttons beside them).
- Text contrast is at least 4.5:1, measured on the real background. For glass panels, measure against a white
  - Known exception (2026-12-05): the white words on the streaming buttons, which are filled with each company's own colour at the owner's request. White on Spotify's green is about 3.3:1 (the green deepened a step from #1ED760 to #1AA34A, owner's request), on Apple Music's red about 3.5:1, on YouTube's red about 3.9:1, on Deezer's purple about 4.2:1 (estimates). Each button also carries the company's logo, and its link has a spoken name.
  page behind them (the worst case).
- Focus is always visible: gold fill with a white ring, or a 3px white outline.

## Check by hand (every change)

1. Tab through the whole page, forwards and back. Is focus always visible and in a sensible order?
2. Open and close each dialog with the keyboard. Does focus go in, stay in, and come back?
3. Read the control's name aloud. Does it make sense with no surrounding context?
4. Turn on reduced motion, forced colours, and 200% zoom. Does it still work and show?
5. Listen with a real screen reader (VoiceOver, NVDA). This has **not** been done yet for this site and is the
   most valuable check still outstanding, along with testing by disabled users.

### Click shortcuts on larger areas
- A whole area may be clickable as a mouse/touch shortcut (an album card plays and opens its tracks; the mini player's
  bar opens the full-screen player) only when everything it does is also a real, focusable, named button nearby
  (Play, the Tracks bar, "Open full-screen player"). The shortcut itself is not focusable, so keyboard users meet each
  action once.
- Nothing shows a pointing hand unless clicking it does something (the hero's big "Ash Stu" used to: removed).
- A part of a button that looks like its own control (the Tracks bar's "Show" / "Hide" chip) stays part of that one
  button - never a button inside a button.


## Flashing and photosensitivity
Checked 2026-12-05 (owner: "ensure nothing on the site is dangerous to someone with photosensetive epilepsy") against WCAG 2.3.1:
nothing may flash more than three times in any one second over an area larger than a quarter of a 10-degree field.
- **Effects the site draws itself.** No animation changes brightness faster than about 1.5 times a second (the badge's
  little red light is the fastest that changes brightness at all, and it is a dot). The quick ones (the hand-drawn "boil"
  of the name, icons and quotes) only nudge small shapes a pixel or two. A firework's glow is under 60px across and there
  is at most one every 1.4 seconds. Never add a blink, strobe or full-area flash; keep any change of brightness slower
  than 3 a second.
- **Film grain.** The grain over the hero moves, but it is fine noise that shifts each dot's brightness by a few percent
  (WCAG excludes fine, balanced noise). The grain over the page's background covers the whole window for the whole visit;
  it was made still on 2026-12-05 out of caution and set moving again that evening at the owner's request. At 9% strength over
  the dark ground a dot can change brightness by about 1.5%, far under the 10% a flash needs.
- **Videos.** The hero reel and the six music videos were measured frame by frame with `scripts/flash_check.py`
  (`python3 scripts/flash_check.py "Video Files"/*.mp4`). None contains flashing lights or strobing. Three (The Cloud for the
  Desert, The Helpful Raven, VCR) are marked FAIL by the script in their last seconds: that is the camera being picked up
  and shaken against a bright sky, which the script cannot tell from flicker. Run it on every new video and look at
  whatever it marks.
- **Reduced motion and "Effects" off** stop the confetti, fireworks, boil, grain movement and reel, as before.
