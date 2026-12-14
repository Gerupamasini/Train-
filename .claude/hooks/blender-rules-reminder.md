【このリポジトリの絶対ルール（詳細は CLAUDE.md）】
1. Blender・3D モデルの作業は、必ず .claude/skills/ の Blender スキルで行う。最初に blender-director スキルを使う。デフォルトのやり方や、blender/ のスクリプトで組み立てる従来の方式は使わない。
2. 3D モデルは毎回スカルプトで作る。コード（スクリプトでの形の計算、geometry-nodes・procedural-modeling、meshy-3d などの AI 生成）で形を作らない。土台はプリミティブだけ。
3. スカルプトするときは、必ず sculpting スキル（と references/brush-guide.md）を読み込んで使う。硬い面は Hard Surface Sculpting で作り、retopology スキルで仕上げる。
4. Blender は Blender MCP 経由で操作する。MCP がつながっていなければ、モデルを作らずに止まって、ユーザーに接続を頼む（bpy スクリプトの出力などの Fallback Mode は使わない）。
