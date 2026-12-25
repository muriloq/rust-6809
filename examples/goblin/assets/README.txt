Goblin artwork

SCnn-WOBBLE.BIN contains a 6,144-byte Wobblemode framebuffer wrapped as
a DECB image at $0E00. The number matches the SITUATION record in the
story CSV. Goblin bundles rows 48–191 and displays them above the PMODE4
footer. All 17 scene BINs are release inputs.

SC39-WOBBLE.BIN is VAULT. Its source is originals/vault-blue-tunic.png.
The release title comes from title-goblin-king-console-wobblemode.BIN,
which fits the full composition within the 144-line title panel.
The original and framing artwork are retained alongside it.

convert_images.py regenerates the first 16 scene BINs from the numbered
source artwork using the EBDT encoder and VDG font. VAULT and the console
title are separate release assets. manifest.json records provenance for
the original batch, including image and framebuffer hashes.
