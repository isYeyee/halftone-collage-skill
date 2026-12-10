# Reference Images Index

> **Agent Loading Rules:**
> - **Skill / Tool Development:** Read `02-annotated-notes/` first, then review remaining folders in batches of 5–8 images to distill visual rules into code.
> - **Runtime Generation:** Do **not** load all images. Match the current task against the Quick Routing table below and load only **2–4** relevant clean examples from `01-final-clean/`.
> - **Strict Rule:** Images in `02-annotated-notes/` are for understanding design intent **only**—never render annotation text, arrows, or redlines into output posters.

## Quick Routing (Runtime Lookup)
| Scenario | Load These Clean Examples |
| :--- | :--- |
| Multi-word location name (split / diagonal type) | `01-final-clean/final-East-Village-1.png` |
| Short location name (stretched / oversized type) | `01-final-clean/final-SoHo-1.png` |
| Dark hero building (inverted white-to-gray title) | `01-final-clean/final-Bushwick-2.png` |
| One-side horizontal bleed composition | `01-final-clean/final-Williamsburg-1.png` |

## 01-final-clean/ (Clean Finished Posters)
| File | Note Pair | Tags | What It Demonstrates |
| :--- | :--- | :--- | :--- |
| `final-Bushwick-2.png` | `final-Bushwick-2-note.png` | `inverted-title`, `mural-hero`, `floating` | Inverted light title over dark brick/mural hero; standard floating margins. |
| `final-East-Village-1.png` | `final-East-Village-1-note.png` | `multi-word`, `diagonal-type`, `heavy-wash` | Multi-word title split diagonally across collage; strong bottom wash buffer. |
| `final-SoHo-1.png` | — | `short-name`, `stretched-type` | Short location name with non-uniform vertical stretch overlapping hero edge. |

## 02-annotated-notes/ (Designer Notes & Callouts — Logic Only)
| File | Clean Pair | Focus | Key Takeaways in Notes |
| :--- | :--- | :--- | :--- |
| `final-Bushwick-2-note.png` | `final-Bushwick-2.png` | `contrast`, `margins` | Explains why title flips to white and how bottom margin stays open. |
| `final-East-Village-1-note.png` | `final-East-Village-1.png` | `typography`, `wash` | Marks motion-blur angle, word split alignment, and wash opacity transition. |

## 03-subject-cutouts/ (Hero Selection, Multi-Cutting & Recombining)
| File | Tags | What It Demonstrates |
| :--- | :--- | :--- |
| `cutout-street-split-before.png` | `multi-cut`, `before` | Original street corridor photo with high-sides, low-center silhouette. |
| `cutout-street-split-after.png` | `multi-cut`, `recombine`, `after` | Left/right halves swapped to form a high-center, low-sides peak. |
| `cutout-stop-sign-extract.png` | `sticker-detail`, `hard-edge` | Isolating a `STOP` sign with a sliver of natural backing context. |

## 04-collage-logic/ (Layering, Overlap, Wash & Margins)
| File | Tags | What It Demonstrates |
| :--- | :--- | :--- |
| `logic-layer-stack.png` | `layer-order`, `wash` | Visual breakdown of cutout → halftone → wash → title → micro-caption stack. |
| `logic-safe-margins.png` | `margins`, `1080x1920` | Exact top (`160–360px`) vs. bottom (`440–480px`) safe area framing. |
