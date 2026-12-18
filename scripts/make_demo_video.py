"""Build a narrated, captioned demo video (1920x1080 MP4) from the documentation screenshots.

Run:  python scripts/make_demo_video.py
Needs macOS `say` (voice-over), ffmpeg/ffprobe and Pillow. Writes demo/Demo_Walkthrough.mp4 and demo/narration.txt.
"""
from __future__ import annotations

import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
OUT = ROOT / "demo"
WORK = OUT / "_build"
W, H, FPS = 1920, 1080, 30
VOICE, RATE = "Aman", 172
BG, FOREST, MINT = (244, 245, 240), (23, 63, 44), (159, 224, 180)
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_B = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
SERIF = "/System/Library/Fonts/Supplemental/Georgia.ttf"

SCENES = [  # (image or card id, caption, narration)
    ("card:title", "Procurement Intelligence · Unicel Greens AI Officer assignment",
     "Procurement Intelligence. An assignment for the AI Officer role at Unicel Greens, by Kshitij Takiar. "
     "Two working tools for a manufacturer's money flows: bid evaluation for projects, and invoice matching for "
     "accounts payable."),
    ("01_overview.png", "One design: Claude reads and judges, tested code computes every number",
     "Both tools follow one design. Claude reads the documents and makes the engineering judgement calls. "
     "Every rupee figure is calculated by tested code, so the numbers can be audited, and the model never "
     "produces a total."),
    ("02_bid_inputs.png", "Task 1 · Bid evaluation: BOQ, specification and three vendor quotations",
     "Task one is bid evaluation. The sample is an electrical package for a new production line: a ten item "
     "bill of quantities, a technical specification, and three vendor quotations, as normal Excel and PDF "
     "files. You can also upload your own. A live run takes about two minutes, so here we open the recorded "
     "live run."),
    ("03_bid_result.png", "The cheapest-looking bid is not the right one",
     "The cheapest looking bid is not the right one. Northgrid is the only bid that meets the specification, "
     "warranty and delivery terms. Bids are compared on a like for like cost: priced at BOQ quantities, with "
     "missing items, freight, and the cost of paying advances added in. Splitting the order would save only "
     "seventy seven thousand rupees, while negotiating to compliant competitor rates is worth three point six "
     "lakh. The comparison shows every line. Green is the lowest compliant rate. Red is a deviation, such as a "
     "twenty kilo amp panel offered against a twenty five kilo amp specification."),
    ("04_bid_findings.png", "Every discrepancy, with severity and rupee impact",
     "Every problem is listed with its severity and rupee impact: an arithmetic error in one quote, a total "
     "overstated by sixty thousand rupees in another, a short quoted cable length, the wrong GST rate, and a "
     "missing item. Claude also flagged two real gaps that nobody planted: the earthing electrode material, "
     "and the electrical inspector approval, which the quote does not confirm."),
    ("05_bid_savings.png", "Split award vs negotiation targets, benchmarked only on compliant offers",
     "The savings view compares a single award with a split award, and sets line by line negotiation targets, "
     "benchmarked only against offers that meet the specification."),
    ("06_bid_recommendation.png", "Award memo written by Claude from the computed figures",
     "Claude then writes the award memo from the computed figures: the ranking, negotiation points with "
     "targets, questions to clarify before the purchase order, and the risks."),
    ("08_invoice_result.png", "Task 2 · Invoice 3-way match: Rs 21 lakh stopped before payment",
     "Task two is in finance. Invoices are often paid on the vendor's figures, because checking them against "
     "the purchase order and what stores actually accepted is slow. This tool reads the purchase order, the "
     "goods receipt register and the invoices, and matches them line by line. One invoice is approved. One is "
     "held, for an overcharged rate and billing beyond the accepted quantity. One is rejected as a renumbered "
     "duplicate. Twenty one lakh rupees is stopped before payment, and every exception comes with a ready to "
     "send email to the vendor."),
    ("09_architecture.png", "Schema-validated · numbers copied as printed · tested · 16/16 planted problems caught",
     "Why it can be trusted. Outputs are schema validated. Numbers are copied exactly as printed, so vendor "
     "errors surface. And the money logic is covered by automated tests. On sixteen deliberately planted "
     "problems, the tool caught all sixteen. A full run of both tasks costs under one dollar."),
    ("card:end", "github.com/JoeArmageddon/unicel-procurement-ai",
     "The code, documentation and results report are on GitHub. Thank you."),
]


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def card(kind: str, path: Path) -> None:
    im = Image.new("RGB", (W, H), FOREST)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((150, 150, 214, 214), 16, fill=(40, 90, 64))
    d.ellipse((168, 168, 196, 196), fill=MINT)
    if kind == "title":
        d.text((150, 260), "UNICEL GREENS · AI OFFICER ASSIGNMENT", font=font(FONT_B, 26), fill=MINT)
        d.text((150, 320), "Procurement Intelligence", font=font(SERIF, 104), fill="white")
        d.text((150, 470), "AI bid evaluation for projects  ·  Invoice 3-way match for finance",
               font=font(FONT, 40), fill=(207, 224, 213))
        d.text((150, 880), "Kshitij Takiar", font=font(FONT_B, 34), fill="white")
    else:
        d.text((150, 300), "Thank you", font=font(SERIF, 120), fill="white")
        y = 480
        for label, val in [("Code & docs", "github.com/JoeArmageddon/unicel-procurement-ai"),
                           ("Results report", "Results_Report.pdf (in the repository)"),
                           ("Built by", "Kshitij Takiar")]:
            d.text((150, y), label.upper(), font=font(FONT_B, 24), fill=MINT)
            d.text((150, y + 36), val, font=font(FONT, 42), fill="white")
            y += 130
    im.save(path)


def page(img: Path, path: Path) -> int:
    """Scale a screenshot to 1920 wide (padding narrower crops to the app background). Returns its height."""
    src = Image.open(img).convert("RGB")
    if src.width < 1440:
        canvas = Image.new("RGB", (1440, src.height + 60), BG)
        canvas.paste(src, ((1440 - src.width) // 2 + 130, 30))
        src = canvas
    h = round(src.height * W / src.width)
    src = src.resize((W, max(h, H)), Image.LANCZOS) if h >= H else src.resize((W, h), Image.LANCZOS)
    if src.height < H:
        canvas = Image.new("RGB", (W, H), BG)
        canvas.paste(src, (0, 0))
        src = canvas
    src.save(path)
    return src.height


def caption(text: str, path: Path) -> None:
    im = Image.new("RGBA", (W, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(FONT_B, 34)
    tw = d.textlength(text, font=f)
    x0 = (W - tw) / 2 - 36
    d.rounded_rectangle((x0, 18, W - x0, 102), 18, fill=(15, 29, 22, 225))
    d.text(((W - tw) / 2, 40), text, font=f, fill=(255, 255, 255, 255))
    im.save(path)


def duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    parts, script = [], []
    for i, (src, cap, narration) in enumerate(SCENES):
        img, capf, aud, mp4 = (WORK / f"s{i:02d}.png", WORK / f"c{i:02d}.png", WORK / f"a{i:02d}.aiff",
                               WORK / f"p{i:02d}.mp4")
        if src.startswith("card:"):
            card(src[5:], img)
            hgt = H
        else:
            hgt = page(SHOTS / src, img)
        caption(cap, capf)
        subprocess.run(["say", "-v", VOICE, "-r", str(RATE), "-o", str(aud), narration], check=True)
        dur = duration(aud) + 1.2
        travel = max(0, hgt - H)
        # hold 1.2 s, glide to the bottom with ease-in-out, hold 1.2 s at the end
        span = max(dur - 2.4, 0.1)
        y = (f"{travel}*(1-cos(PI*min(max(t-1.2,0),{span:.3f})/{span:.3f}))/2" if travel else "0")
        filt = (f"[0:v]crop={W}:{H}:0:'{y}',format=yuv420p[bg];"
                f"[bg][1:v]overlay=0:{H - 140}:format=auto,format=yuv420p[v]")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS), "-i", str(img),
                        "-loop", "1", "-i", str(capf), "-i", str(aud), "-filter_complex", filt, "-map", "[v]",
                        "-map", "2:a", "-af", "apad", "-t", f"{dur:.2f}", "-r", str(FPS), "-c:v", "libx264",
                        "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
                        str(mp4)], check=True)
        parts.append(mp4)
        script.append(f"[{i + 1}] {cap}  ({dur:.0f}s)\n" + textwrap.fill(narration, 100) + "\n")
        print(f"scene {i + 1}/{len(SCENES)}: {dur:.1f}s")
    lst = WORK / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    final = OUT / "Demo_Walkthrough.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    "-movflags", "+faststart", str(final)], check=True, cwd=WORK)
    (OUT / "narration.txt").write_text("DEMO VIDEO NARRATION SCRIPT\n\n" + "\n".join(script))
    print(final.relative_to(ROOT), f"{duration(final):.0f}s", f"{final.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
