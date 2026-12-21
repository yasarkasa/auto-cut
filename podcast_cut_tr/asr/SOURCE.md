# Recut Türkçe source

The copy of `transkript.py` is byte-identical to Eren Kahraman’s
`<local>/Documents/ChatGPT/Sinema Kariyeri/Recut Türkçe/Kaynak/motor/transkript.py`.
Here `<local>` means the original author's home directory. No other project
modules are imported by the engine. Eren's source is included under the project MIT license.
The original files remain outside this repository.

| Copied file | SHA-256 |
|---|---|
| `transkript.py` | `6239888f20881f8a1f80c21c05805d42a5223d1837e84545f268871ad4efeb8a` |

The package imports the engine inside a worker with the same Python executable
as the editor. This isolates NumPy and MLX from the frozen feature pipeline
and keeps the parent-watch pipe open. The worker applies silence skipping and
the filler pass without name hints. The ASR package pins come from
`Kaynak/motor/kilitli-surumler.txt`. The model revision comes from
`Kaynak/Sources/Model.swift`. Model files, sizes and SHA-256 values are in
[product_models.json](../../configs/product_models.json). External dependencies
and pretrained weights retain their respective licenses.
