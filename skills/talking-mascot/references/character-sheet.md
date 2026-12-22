# Getting a character sheet

Any image generator that keeps a character consistent works. Give it a picture of the character, or describe it, with this prompt:

> Character sheet of [the character], 12 poses in a 4 by 3 grid, same character, same size and same lighting in every pose. Full body or waist up, the same framing in all of them. Plain solid white background, no shadows on the floor, no text, no borders, wide empty space between poses, nothing touching or overlapping.
> Poses: standing neutral, waving with open mouth, pointing to the side with open mouth, finger up with a light bulb and open mouth, celebrating with arms up and open mouth, shocked with open mouth and hands on the cheeks, thinking with a hand on the chin, pleading with hands together and open mouth, shrugging with open mouth, arms crossed with sunglasses, confused with a question mark, crying.

Pick a background colour the character does not have. For a white character, ask for solid green (`#00FF00`) or a transparent PNG.

The open mouths are what lets the character move its lips later, as long as no hand covers them.

What makes a sheet cut badly:

- poses that touch each other: ask again with more space between them
- a gradient or a scene as background: ask for a flat colour
- a low-resolution image: each pose should be at least 300 pixels tall
