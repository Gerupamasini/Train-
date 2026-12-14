【このリポジトリの絶対ルール（詳細は CLAUDE.md）】
3D モデルは「Blender の Python スクリプトで形を組み立てる → GLB に書き出す → サイトの model-viewer で表示する」の流れで作る。
1. 形は blender/<id>/ の Python スクリプト（bpy、共通処理は blender/lib/）で組み立てる。スクリプトの実行だけで再現できるようにする。手作業・スカルプト・Blender MCP の対話操作・AI 生成で形を作らない。
2. python3 blender/<id>/export.py で models/<id>/game/<id>_<塗装>.glb（詳細版）と <id>_<塗装>_lod1.glb（軽量版）に書き出す。
3. site/ の model-viewer（three.js）で表示する。site/catalog.json に登録し、tools/build_site.py でサイトを組み立てて確かめる。
4. .claude/skills/ の Blender スキルは計画・寸法・チェックリストの参考に使う。MCP の手順やスカルプトは使わず、スクリプトで行う。
