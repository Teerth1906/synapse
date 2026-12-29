import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(11, 4.4))
ax.set(xlim=(0, 11), ylim=(0, 4.4))
ax.axis("off")
ink = "#14344a"
green = "#05635c"


def label(x, y, s, c=ink):
    ax.text(
        x,
        y,
        s,
        ha="center",
        va="center",
        weight="bold",
        color="white",
        bbox=dict(boxstyle="round,pad=.65", fc=c, ec="none"),
    )


def arrow(a, b, y, text):
    ax.annotate("", (b, y), (a, y), arrowprops=dict(arrowstyle="->", lw=2, color=green))
    ax.text((a + b) / 2, y + 0.21, text, ha="center", color=ink, fontsize=10)


for y, name in [
    (3.3, "B    /    Previous rule"),
    (1.45, "C    /    Require a visible reopening"),
]:
    ax.text(0.1, y + 0.73, name, color=green, fontsize=15, weight="bold")
    label(1.3, y, "RESET")
    label(9.9, y, "CLOSED", green)
arrow(2.12, 9, 3.3, "First valid angle ≤ 30° with opening ≤ 20%")
label(5.55, 1.45, "ARMED OPEN", green)
arrow(2.12, 4.55, 1.45, "Wait for open¹")
arrow(6.6, 9, 1.45, "Opening ≤ 20%")
ax.text(
    0.1,
    0.6,
    "¹ Opening ≥ 35% for ≥ 100 ms across ≥ 3 valid samples, each gap ≤ 75 ms.",
    color=ink,
)
ax.text(
    0.1,
    0.18,
    "Both reset at startup, on invalid input or above 30°. A closed hand releases at ≥ 35% opening.",
    color=ink,
)
fig.savefig("figures/01-States.png", bbox_inches="tight", dpi=160, facecolor="#f3f7f6")
