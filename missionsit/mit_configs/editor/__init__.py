# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The letter editor that every letter-writing doctype shares.

Its settings (the default look, each missionary's style, the blocks it offers and the doctypes that have it
beyond renderer.BUILTIN) are the Editor tab of Mit Configs Settings. renderer.py draws a letter, paper.py lays
out printed pieces and api.py answers the editor. The editor itself is a Vue bundle,
public/js/letter_editor.bundle.js, mounted on the form of every registered doctype by public/js/letter_editor.js.
"""
