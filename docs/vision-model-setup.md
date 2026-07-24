# Ollama 瑙嗚妯″瀷瀹夎涓庨獙鏀?
褰撳墠鏈満鐘舵€侊細

- Ollama 鏈嶅姟鍙闂€?- 宸插畨瑁?`moondream:latest`锛宍ollama show moondream` 澹版槑 `vision` 鑳藉姏銆?- `artifacts/ollama_vision_inventory.json` 鏄剧ず `vision_capable_count=2`銆?- `artifacts/ollama_test_report.json` 鏄剧ず鏂囨湰妯″瀷鍜岃瑙夋ā鍨嬪潎鐪熷疄璋冪敤鎴愬姛锛屼笖 `image_sent=true`銆?
## 璺緞 A锛歄llama 鍘熺敓瑙嗚妯″瀷

褰撳墠宸茬敤鏈€灏忔ā鍨嬭窇閫氶獙鏀讹細

```powershell
ollama pull moondream
ollama show moondream
$env:TEXT_MODEL="qwen3.6-35b-ts:latest"
$env:VISION_MODEL="moondream"
python scripts/check_ollama_vision_capability.py
python scripts/test_ollama_pipeline.py
python scripts/acceptance_audit.py
```

鍙€夋ā鍨嬪拰瀹樻柟 tags 椤靛綋鍓嶄綋绉細

| 妯″瀷 | 瀹樻柟 tags 椤典綋绉?| 鎺ㄨ崘绌洪棽纾佺洏 | 鐢ㄩ€?|
| --- | ---: | ---: | --- |
| `moondream` | 1.7 GB | 鑷冲皯 3.4 GB | 灏忓瀷瑙嗚妯″瀷锛屽凡鐢ㄤ簬璺戦€氬浘鐗囪緭鍏ラ獙鏀?|
| `llava:7b` | 4.7 GB | 鑷冲皯 9.4 GB | 閫氱敤瑙嗚鐞嗚В锛岃川閲忓崌绾ч€夐」 |
| `llama3.2-vision:11b` | 7.8 GB | 鑷冲皯 15.6 GB | 鏇撮噸鐨勫浘鍍忔帹鐞嗘ā鍨嬶紝寤鸿鍐呭瓨/鏄惧瓨鍏呰冻鏃朵娇鐢?|

鏉ユ簮锛?
- https://ollama.com/library/moondream/tags
- https://ollama.com/library/llava/tags
- https://ollama.com/library/llama3.2-vision/tags

鍥炴粴锛?
```powershell
ollama rm moondream
python scripts/check_ollama_vision_capability.py
```

## 璺緞 B锛歎nlimited-OCR-GGUF 涓撶敤鏈嶅姟

Unlimited-OCR-GGUF 灞炰簬瀹為獙璺緞锛屼笉浣滀负榛樿绋冲畾鑳藉姏瀹ｄ紶銆傞」鐩笉鍐嶆彁渚涜嚜鍔ㄤ笅杞借剼鏈紝蹇呴』鐢辩敤鎴锋墜鍔ㄤ粠 Hugging Face 涓嬭浇銆?
Hugging Face 椤甸潰锛?
```text
https://huggingface.co/sahilchachra/Unlimited-OCR-GGUF/tree/main
```

闇€瑕佷笅杞藉苟鏀惧叆 `models/unlimited-ocr/` 鐨勬枃浠讹細

- `Unlimited-OCR-Q4_K_M.gguf`: 1,950,326,784 bytes (1.82 GiB / 1.95 GB)
- `mmproj-Unlimited-OCR-F16.gguf`: 811,876,448 bytes (0.76 GiB / 0.81 GB)

鍚堣锛?,762,203,232 bytes (2.57 GiB / 2.76 GB)銆?
寤鸿棰勭暀纾佺洏锛氳嚦灏?5.15 GiB銆?
鏈熸湜鐩綍锛?
```text
models/unlimited-ocr/Unlimited-OCR-Q4_K_M.gguf
models/unlimited-ocr/mmproj-Unlimited-OCR-F16.gguf
```

鏈湴 CLI 鍥剧墖娴嬭瘯褰㈡€侊細

```powershell
llama-mtmd-cli ^
  -m models/unlimited-ocr/Unlimited-OCR-Q4_K_M.gguf ^
  --mmproj models/unlimited-ocr/mmproj-Unlimited-OCR-F16.gguf ^
  --image data/real_format_sample/architecture_real_sample.png ^
  -p "<|grounding|>Convert the document to markdown." ^
  --temp 0
```

濡傛灉鏆撮湶涓?OpenAI-Compatible 鏈嶅姟锛?
```env
UNLIMITED_OCR_BASE_URL=http://127.0.0.1:8080/v1
UNLIMITED_OCR_MODEL=Unlimited-OCR-Q4_K_M
UNLIMITED_OCR_API_KEY=
```

鐒跺悗杩愯锛?
```powershell
python scripts/test_unlimited_ocr_compat.py
python scripts/test_ocr_providers.py --providers unlimited-ocr
```

鍥炴粴锛?
```powershell
Remove-Item -Recurse -Force models/unlimited-ocr
python scripts/test_unlimited_ocr_compat.py
```

## 瀹夊叏瑙勫垯

- 搴旂敤鍜屾祴璇曡剼鏈笉寰楄嚜鍔ㄤ笅杞藉 GB 鏉冮噸銆?- 妯″瀷鏉冮噸銆佸閮?PDF銆佹覆鏌撻〉闈㈠拰鐢熸垚 artifact 涓嶆彁浜ゅ埌 Git銆?- 妯″瀷鏂囨湰涓嶈兘鐩存帴鐢熸垚姝ｅ紡闂锛屾寮忛棶棰樺繀椤绘潵鑷‘瀹氭€ц鍒欐垨鍑犱綍璇佹嵁銆?- Markdown-only OCR 涓嶈兘褰撲綔鍙俊 bbox 鍑犱綍缁撴灉銆?
