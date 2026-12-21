# Screen design

Approved by Mughees on 21 December 2026, from a mockup of seven states: start, reading, results, Arabic, no match, error and phone.

![The results screen](../images/leasing-desk.png)

## Ideas

- **The client's message is the centrepiece.** Each phrase the app used is underlined, with what it was understood to mean written underneath. A broker can see a misreading at a glance. Solid lines are firm needs, dashed lines are "if possible", and dotted amber lines are words the app could not use.
- **Prices sit on a bar** showing the usual range of similar registered contracts, with the count and how far back it looked. There is no "good deal" badge, because the comparison typically misses by about 8% ([why](../data/rent-window.md)).
- **The reply is the broker's.** It is editable, copied by hand, and never sent from the app.
- **Nothing is hidden.** "See what Claude was sent" shows the text after names and contacts were replaced. "Every check" shows each need against each home.

## Look

The colours come from a rent cheque: pale green paper and ballpoint blue.

| Name | Colour | Use |
|---|---|---|
| ink | `#1B3A8C` | Underlines, buttons, links |
| text | `#1F2430` | Body text |
| muted | `#4F5A68` | Secondary text |
| tint | `#DFEAE3` | Session list |
| soft | `#F1F6F3` | Reply panel |
| range | `#A9C4B4` | The usual range on rent bars |
| amber | `#7A4B00` on `#FCE7B8` | Things to confirm, prices outside the range |
| warn | `#9B2335` | Needs a home does not meet |

The typeface is Readex Pro, which covers Latin and Arabic in one family.

## Accessibility

- Every control is a real button, link or labelled field, with a visible dark blue focus ring (#1B3A8C, at least 3:1 against every background it sits on).
- Text meets 4.5:1 contrast. Rent bars have a text label for screen readers.
- Arabic messages and replies read right to left.
- The phone layout stacks, with no sideways scrolling at 375 pixels.
