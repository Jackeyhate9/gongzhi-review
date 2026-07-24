"""Windows bootstrap for build123d font discovery.

Some Windows installations contain files with font extensions that fontTools
cannot parse. Registering the alias expected by build123d avoids its eager scan
of every system/user font while leaving OCCT's normal font manager available.
"""

try:
    from OCP.Font import Font_FontMgr
    from OCP.TCollection import TCollection_AsciiString

    _manager = Font_FontMgr.GetInstance_s()
    _manager.AddFontAlias(
        TCollection_AsciiString("singleline"),
        TCollection_AsciiString("Arial"),
    )
except Exception:
    # The bridge status probe will report the actionable OCP/import failure.
    pass
