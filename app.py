from __future__ import annotations

from hms_gui import AplicatieHMS


def main() -> None:
    """Punctul de intrare principal pentru interfața grafică a clinicii HMS."""
    app = AplicatieHMS()
    app.mainloop()


if __name__ == "__main__":
    main()