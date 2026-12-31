# Owner decisions

These are the owner's choices for ashstu.art, newest wins. Never reverse one without asking. When code carries out a decision, cite its line here, e.g. `(DECISIONS: one card open)`.

## Look
- **Brand principles** (2026-11-29): when the owner says this, it means standardise onto one grid (8px), with glass, squircle corners, quiet motion and accessible states. It is not a request to restyle.
- **Buttons** (2026-11-11): every button comes from the Button system in `shared/system.css` and shows a picture and a word.
- **Button kinds** (2026-12-04): stream, expand, close, download, play/view, settings and nav each have their own colour.
- **Streaming buttons** (2026-12-05, deepened 2026-12-08): solid company colour, white logo and word, never greyed out, at least 4.5:1 contrast.
- **Fonts** (2026-12-05): the interface is SF Pro and lyrics/body are SF Compact Text (the owner has permission). Decorative faces, the logo, headings and the quote stay as they are.
- **Section panels**: every section keeps its solid panel. About has no header. Keep the dark-to-white sky fade before About.
- **Artwork is square everywhere** (2026-12-13). Video thumbnails keep 10px corners.
- **Toolbar** (2026-12-08/09): the six-block logo (all blocks straight) is centred. Desktop has Home and the pages on the left, Search · Settings · Listen on the right. Phones show Menu · logo · Listen. All toolbar CSS lives in one block, "THE TOOLBAR AS IT STANDS". Its look (2026-12-28, from the redesign: "i think the toolbar for one can be implemented"): no fill on its buttons until pointed at (gold as before), Listen the one cream-filled button; sizes, order and places unchanged. Its buttons carry the same slate outline as every other button (2026-12-28: "i dont like that some buttons have outlines and some dont. i said consistency is important"; "Outline on all").
- **Headings and every button** (2026-12-28, from the redesign: "do the lighter headings and thinner section buttons too", then "all the buttons across the site are inconsistent"): headings have a soft lift, not the 3px grey block shadow. Every button is an outline in its kind's colour (Close red, the rest slate) with no fill until pointed at, then gold; streaming tiles keep their company colours; the toolbar's buttons have the same outline; Listen and the streaming tiles stay filled (the hero's Expand did too until 2026-12-29, see the next entry) ("Keep those filled", 2026-12-28); the phone Menu's buttons (Site settings included), the Privacy page's Home, the 404 page's buttons and the full player's Play follow the same outline (2026-12-29; stress layout checks it); the arrows laid over a playing video keep their dark backing.
- **Page order** (2026-12-28: "i like the press kit going after the music and videos. also put the painting and quote between the videos and press kit, not as a section but just sort of a separator"): Music, Videos, Press Kit, Contact, then the quote and painting last (2026-12-28, later the same day: "make the painting section go last"). The toolbar and Menu follow the same order. Where Press Kit or Contact is at the end of the page (a short quote and painting on a tall screen), shutting one with the page's end on screen slides its button down as the page shortens ("Let the button slide", 2026-12-28): the footer rule of 2026-12-04 wins over the still-button rule there, and only there.
- **Expand and Close, one shape** (2026-12-29: "The expand /close buttons all need consistency"; chose "Outline it" for the hero's Expand and for the album's on phones, and "Arrow beside word"): every Expand and Close is 44px tall with its picture beside its word, 13px lettering and an 18px picture - the hero's Expand (now the slate outline too; this ends its 2026-12-28 filled exception), the section buttons (and Download beside the Press Kit's), each album's (on phones an outlined button inside the card, red when it says Close, no longer a bar along the bottom), and the Close of the full player, the viewer and the Search/Settings panels, with Minimize beside it the same ("make the minimize button the same as the close button"). Listen and the streaming tiles stay filled; other phone buttons keep the picture over the word (2026-12-02).
- **Redesign pieces not taken** (2026-12-29): no Substack, Patreon or Facebook links on the pages (the Substack and Patreon buttons were removed on purpose, 2026-08-07/09; they stay in the Fact Sheet and the search-engine data); no sentence about ash stu in the hero (not over the photo, and the featured panel is for the featured release only); the press kit keeps no pictures shut or open ("the kit stays a list", 2026-12-04): a strip on the shut kit would preview pictures the open list does not show.
- **Favicon** (2026-12-13): six colour blocks filling the square, no letters.
- **No page-wide film grain** (2026-12-18). The hero's own grain stays.

## Home
- **Hero photo red box**: the marked area (8.56–99.35% across, 5.53–96.94% down) shows in full at every window size, and the photo never shrinks.
- **Featured panel**: shows the upcoming release (My Anima) with a gold "Upcoming Release" tag. Its only action is "Expand", which opens the album in Music. **No Play button** (2026-12-18).
- **How the site describes ash stu** (2026-12-23): one sentence, from the press kit bio - "ash stu is a singer-songwriter from Guthrie, Oklahoma, formerly known as Ashton Stubblefield." The owner chose it "without 'outsider'" over the metadata's "outsider singer-songwriter". The songs' genre tag (MP3s, song schema) is music metadata and stays.
- **Shows** (2026-12-23): built but dormant - "add the capability for shows to be added in the future. just make it dormant for now". `shows.json` (format in CONTENT.md) is `[]`; with a date to come the build adds a folding Shows section after Videos and a Shows button in the toolbar and menu.
- **Hero reel** (2026-12-12): a plain 2.7s fade with no slow-down at the end, then a 9s rest on the photo.
- **Every window size** (2026-12-10): not just device sizes. No sideways scroll, the name never wraps or sits under the toolbar, and the cover is at least 96px.

## Music and motion
- **One card open** (2026-12-11): opening any card closes all others.
- **Stars never move** (2026-12-02): a placed star is never moved or deleted.
- **Cards** (2026-12-11/15): a card folds as it closes, its content rising with the bottom edge. Albums open as that fold in reverse.
- **No jitter, judged on an iPhone**: no per-frame scrolling during motion.
- **Glides on the graphics chip** (2026-12-18): restructure the album card so every edge is a moving layer, with the same look as today. Try it at a test address on the iPhone before it replaces the live glides.
- **Open album cover** (2026-12-20): "smaller cover" - an open album's cover is as big as leaves its Listen-on buttons the size they are shut (names never wrap), up to 288px; where that would be smaller than a shut cover, the Listen-on card runs under the cover.
- **Titles never wrap** (2026-12-16): row names stay on one line and scroll sideways.
- **The playing song** (2026-12-04/05): the highlight covers the whole row, number included. Pause is a plain pause symbol. No level bars beside the length.
- **Songs not out yet** (2026-12-18): a quiet "Soon · Unreleased" note, not styled like a song.
- **UI sounds** (2026-12-13/17): Mellotron flute. Sound plays only on a completed click, and slide-off presses are silent.
- **One press, one change** (2026-12-10): no double-toggles, no ghost clicks.
- **No sing-along captions** (2026-12-13). Plain captions stay.

## Pages and documents
- **Document standard** (2026-12-06): `KIT_DOC` in `index-src.html` sets the viewer, the PDF and the Word file together.
- **Privacy** (2026-12-10): the formal title is "Privacy & Safety Promise"; the heading is "My Privacy & Safety Promise".
- **ashstu.art/hi** is printed on QR codes: never delete or rename `hi/`.
- **Nothing below the footer** (2026-12-06/07): pulling past the end shows only the footer colour.
- **Credits never cover a picture** (2026-12-22): "dont obstruct any image with its credit" - a photo or painting credit sits under its picture (or on the viewer's line under it), never on it.
- **Mia Baker's painting** (2026-12-22): beneath the About quote only, square corners, on a paper mat with no frame (a wooden frame was tried and removed the same day), credited "Painting: Mia Baker" with a link to her portfolio. Full screen (2026-12-29: "In full screen the painting shouldn't have rounded corner, and there should be no header as the title is already below"): square corners, no title and no band above it; Close stays, and the label under it gives the title.

## Working
- **Push every verified change live** without waiting to be asked (2026-12-06).
- **Copy and creative direction are the owner's**: change them only on request.
- **About quote** (2026-12-22): ash's own lines from "Somewhere, Sometime" ("Blast away with me, towards the stars / Into the eye, of the man in the moon"), uncredited - "it will be implied i said it". No rotating quotes.

## The artist's other names (2026-12-24)
Owner: "remove the ash stu Media and Ashton Stubblefield Music names". The artist schema's only other name is "Ashton Stubblefield" (stress.py pages checks it).

## What AI tools should answer to "who is ash stu" (2026-12-24)
Owner, with a screenshot of an AI answer card: "i want an AI to provide this everytime you look up 'who is ash stu'". Chosen: keep the one sentence ("singer-songwriter", not "Outsider Folk"), "formerly known as Ashton Stubblefield" (not "stage name of"), music only (Substack stays a link, no writing claim), he/him. llms.txt opens with a "Who is ash stu" facts block (sentence, photo, releases, official site, profiles); every page's artist schema carries his photo and profiles. No "solo acoustic" setup line (the owner had it taken off the site).

## The headshot is the original (2026-12-25)
Owner, sending the untouched 400x400 frame: "replace the headshot with this original", then the full 1196px frame: "mimicking that crop pixel for pixel, use this original high resolution". Every copy (Images/ash-stu-headshot.png/.webp, the press kit's Headshot.png, its small picture and viewer copy) is the full frame cut to the 400px original's square (x 173-1028, y 32-887 of the 1196px frame, found by matching the two; every edge within 0.14px), ungraded and unscaled at 855px. The relit, enlarged copy of 2026-12-03 is retired. Both originals are kept untouched in 'Unpublished assets/Press kit originals/'; scripts/match_photos.py makes the copies from the full frame.

## Mia Baker's painting shown as a gallery shows a work (2026-12-26)
Owner: "does it show the artists work in its best possible manner" ... "use Untitled (Somewhere, Sometime) and do all three". She never named it, so it is *Untitled (Somewhere, Sometime)* (the gallery form for a work its artist left untitled; the brackets describe, they do not claim a title). A paper mat about a sixth of the painting's width, weighted at the bottom (32/32/40px on a phone, 24/24/30 on the smallest, 46/46/58 at 768px, 64/64/80 at 1280px), the painting 238px on a phone and 368px on a wide screen; a tap opens it full size (1931px) in the photo viewer, with no Download; under it a centred wall label: "Mia Baker, *Untitled (Somewhere, Sometime)*, 2022. Oil pastel.", her name linking to her portfolio. The full-size file is kept in 'Unpublished assets/'.
Retitled the same day (owner: the painting is based on the moon of Georges Méliès's 1902 film A Trip to the Moon - "do after"): *Untitled (after Méliès's A Trip to the Moon)*, "after" being the gallery word for a work made from another; the film's title inside it is set upright.

## Photographs carry the painting's wall label (2026-12-26)
Owner: "i display photographs that arent consistent with how i displayed mias painting" - chose a label like the painting's, no mat (press photos are shown unmatted so press see the exact crop). Jacci Mace took the Headshot and Guitar ("credit Jacci Mace, she took all the rest"; Guitar's camera tags: Jacci Mace, MACEPHOTOCENTRAL, 27 April 2022); Emma Evans took Keyboard. Neither named a photo, so each is *Untitled*; a year only where known. The kit's rows, its photo viewer and the Fact Sheet read "Jacci Mace, *Untitled*, 2022. Photograph."; the viewer shows the painting's label the same way. The kit stays a list (2026-12-04).

## Hero photo credited; every picture's own details (2026-12-26)
Owner: "credit Jacci Mace on the hero photo too" (her credit had been removed everywhere on 2026-11-21; this restores it, without her old Facebook link). The hero's label, "Jacci Mace, *Untitled*, 2022. Photograph.", sits under the photo's bottom right corner on a phone and just past it on a wide screen, never on it, and is shown only while the photo is: the live reel that plays over it is not hers. Owner: "ensure all the image metadata is perfect for each image on the site" - every published picture is stripped of where and on what it was made (Profile-7.jpg, which carried its GPS place, is removed from the site and its whole git history; a copy without the place is kept in Unpublished assets), keeping its colour profile and any Content Credentials (Cat_solo.png's record that an image generator made it); a photo whose maker is known names them, title, year and the kit's credit wording (scripts/image_credits.py, run by every build; stress links checks it). The home page's photo schema names her too.

## No credit, date or copyright for the Headshot and Guitar photos (2026-12-27)
Owner: "remove all credit to jacci mace, the date those photos were taken, or the copyright." This reverses the two entries above for her photos. The hero photo has no label. In the press kit the Headshot and Guitar keep the painting-style label without a maker or year ("*Untitled*. Photograph."), so they still match the Keyboard photo; the Fact Sheet says the same. No page's schema names a photographer, credit or copyright for them, and every copy of them (the hero, the alley shoot, the staircase headshot, the share card, the email photos, the kit song cover) carries no maker, date, credit or copyright in its file, only its colour profile (scripts/image_credits.py). Emma Evans's and Mia Baker's credits are unchanged.

## A swipe moves through the viewer's files (2026-12-29)
Owner: "add swipe functionality to the epk items, and all groups of media in a row". In the one viewer, a finger drawn sideways by 60px or more does what Next (to the left) and Previous (to the right) do: the press kit's photos, videos and documents in their one order (on into its songs, which open in the player and swipe there as before), and the Videos section's videos. Touch only - a mouse has the arrows and the keys. Not from a button, a link or a slider, the foot of a video (its time bar), anything that scrolls sideways itself, or while words are selected; up and down still scrolls a document and minimizes a video. The picture changes at once, with no slide. The painting is alone, so a swipe there does nothing.

## Lyric lines stay whole (2026-12-30)
Owner: "I don't like the look of the wrapping lyrics", then "id rather the lines not wrap at all. i wish they just fit better". An album song's lyrics are sized so the song's longest line fits on one row: 16.5px when it already fits, smaller only as far as that line needs, never under 12px. A song that cannot fit at 12px wraps just its long lines, broken near their middle with the second row indented. This replaces "always the body size, never shrunk".

## The About quote is its second half only; the painting's label is three lines (2026-12-30)
Owner, in one conversation: "remove the painting and the quote"; of the lyric, "so cliche"; of the painting, "she made it for me though, about that lyric"; then "what if i just quote the second part" and "add it without the comma". The quote above the painting is now only: "Into the eye of the man in the moon" (no comma; the first half, "Blast away with me, towards the stars", is not to be put back). Mia Baker's painting stays beneath it as before. Its label is three lines (owner: "three lines"): "Mia Baker, Untitled, 2022. Oil pastel." / "After Méliès's A Trip to the Moon." / and, in the owner's words, The original artwork of "Somewhere, Sometime". The title is plain Untitled; the Méliès note left the title for its own line.
Later the same day the owner removed the label's third line ("remove this line: The original artwork of "Somewhere, Sometime"."): the label is two lines, "Mia Baker, Untitled, 2022. Oil pastel." / "After Méliès's A Trip to the Moon."

## No About section; the painting is behind a Painting button in its song's row (2026-12-30)
Owner: "actually remove the about section altogether"; of where the painting should go, "what if its inside of the collapsed song row", "find a way to do both. while showing the painting properly"; it was first shown in the row itself, then, the same day: "Put the painting behind its own button which would be on the row like the lyrics or download button". The home page's About section and its quote are gone; the page ends after Contact. The "Somewhere, Sometime" row of My Anima has a third button, Painting, drawn as Lyrics and Download are: on a phone it runs the width of the row under those two, from 601px it sits under them, as wide as both. It opens Mia Baker's painting full size with its two-line label ("Mia Baker, Untitled, 2022. Oil pastel." / "After Méliès's A Trip to the Moon."). The painting is not drawn on the page itself, is not the song's or the album's cover, and the player does not show it. The word "Painting" is the first word of the button's spoken name and was my choice; the owner may change it. ashstu.art/about/ stays for search engines and opens at the Press Kit card. This reverses "beneath the About quote only" (2026-12-22).

## Lettering never goes black on an unfilled button (2026-12-30)
Owner: "when i click a button on mobile, the highlight holds and turns the text black. since there is no button fill and the background is dark, never make the text black". A phone keeps a tapped button "hovered"; the gold fill is for a mouse only, so the dark lettering that goes with it is too. A button's word and picture turn dark only where a light fill is behind them.

## The Painting row carries no extra gap (2026-12-30)
Owner, of the desktop row: "vertically tighten the somewhere sometime row". From 601px the row ends 8px sooner: the space under the Painting button is what every other row has under its buttons. The button stays on its own line under Lyrics and Download; putting it on the song's line would move that song's length out of line with the others.

## A video row's YouTube button is an outline (2026-12-30)
Owner, after my scan said "in Videos, the red YouTube button outweighs Play ... six solid red blocks down the list": "fix ... 5". In the Videos list each row's YouTube button is drawn like the Play beside it (outline, picture over word), its logo still YouTube's red. The section's own "Watch on YouTube" tile, and every other streaming tile, stays filled ("streaming tiles stay filled").

## The phone player bar is one row (2026-12-30)
Owner, 2026-12-05, with a picture of five buttons: "make the mini player have these buttons on mobile. reasonably sized". Owner, 2026-12-30, after my scan said "the phone player bar is tall ... it could be one row: cover, title, Play/Pause, Expand. Shuffle, Previous, Next and Repeat are already in the full player": "i meant 2 and 5". Up to 600px the bar is the song with Expand, Play and Close on one row and the time line under it (95px; it was 149px). Shuffle, Previous, Next and Repeat are in the full player; a swipe on the bar still changes song. From 601px the bar is unchanged. This reverses the 2026-12-05 five-button phone bar at the owner's word.
