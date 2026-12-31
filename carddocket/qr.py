"""A UPI link as a QR code, for paying from a laptop: scan it with any UPI app on your phone."""


def rows(text):
    import segno
    return ["".join("1" if x else "0" for x in r) for r in segno.make(text, error="m", micro=False).matrix]
