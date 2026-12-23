# AI Knowledge Assistant

## 部署限制（最優先，2026-11-12）

本 repo 的 main 會由作者的自架伺服器自動部署（GitHub Actions 發布映像 → 伺服器 CD 自然輪詢、先備份與隔離演練再切換）。在本機或任何 AI 工具修改時，**下列規則優先於本檔其他內容**：

1. **短分支驗證後快轉（2026-12-23）**。從最新 main 開 codex/ 短分支，不必開 PR。推送 codex/ 分支自動觸發 `devflow-verify.yml`，以 push 事件的 verify 結果為準。獨立審查與同一 SHA 的 verify 成功、主線仍是原基準且符合下列資料契約後，才以一般 push 將已驗證的 SHA 快轉到 main。管理員同受限，禁止強推、刪除 main、未驗證直推。若基準或內容改變須重新審查及驗證。由未參與該修改的另一位審查者或 AI 獨立核對，在任務紀錄保存 SHA、意見與驗證結果。維持現有自動發布流程，不手動部署。此規則取代舊的 PR 和直接推送說明。
2. **本機開發用本機資料庫**：用 repo 內的 docker compose／說明啟動全新空資料庫，不要連線或下載正式資料庫，不要把帳密、token、`.env` 寫進 Git。
3. **受保護路徑（CD 資料契約）**：若修改下列路徑，CD 會拒絕自動部署。請先停下，告知作者在伺服器端執行受控切換（contract switch）後才能快轉主線：
   - `config/`（含 `local-rag-artifacts.json`）
   - `scripts/local-deploy.py`、`scripts/local-model-runtime.py`
   - `backend/src/main/resources/`
4. 只在本機跑測試、編譯、啟動，不會修改上述檔案（Maven 會把 resources 複製到 `target/`，該目錄已被忽略）。
5. 新增或更換模型需作者先在伺服器放好固定 SHA-256 的模型檔；Atlas 不公開。不使用付費模型 API。

push 前請用 `git diff --stat origin/main` 確認是否動到受保護路徑，並在交接中註明。

Build this independent Java backend / Vue portfolio project in this directory only.
Do not change developer-portfolio, e-commerce-platform, shop, or other projects.

## First milestone

Implement a locally runnable document knowledge assistant with verifiable sources.
Read docs/INITIAL_BRIEF.md and docs/PROJECT_PLAN.md before coding.
Start with Markdown ingestion, versioned chunks, retrieval, citations and a Vue interface.
Include document update/delete behavior, no-evidence handling and a fixed evaluation set.
Keep retrieved document text as data, never as application instructions.

## Engineering

- Prefer Java / Spring Boot and Vue 3 / TypeScript. Verify dependency compatibility using official documentation.
- Reuse existing JDK, Maven and Node. Do not install or start global database/Docker services.
- Select unused loopback ports; suggested backend 8081, frontend preview 4175.
- Never print secrets or store credentials in source. Do not invent a provider key.
- If provider credentials are unavailable, implement a clearly labelled offline baseline and an optional provider adapter. Keyword retrieval is not vector retrieval; extractive output is not an LLM response.
- Keep external paid model execution pending until provider access and spending scope are established.
- Run meaningful backend tests, frontend type checking and production build.
- Record actual tests, evaluation conditions, limitations, screenshots and startup commands in README and docs/VERIFICATION.md.
- Do not claim unexecuted integrations, accuracy improvements, semantic embeddings or completed AI features.
- Commit and push main according to the user-authorized workflow below; deployment requires its own task authorization.

## 工作階段與 context 安全規則

本規則適用於整個展示平台的各倉庫與長任務；交接及保存進度的優先級高於繼續實作。

1. 長任務期間若能取得 context／token／usage／使用額度狀態，必須主動檢查，至少在規劃下一階段及完成里程碑時核對；不得捏造剩餘數字。沒有可用介面時，依已知限制與任務規模保守安排階段及保存點。
2. 不可等到限制耗盡才交接；開始大型階段前，須預留相關測試／build、更新交接、commit、push 與遠端核對所需的 context 及額度。
3. 判斷剩餘 context 或使用額度可能不足以安全完成下一階段並保存時，立即停止新增大型修改，縮小本輪範圍，先收尾目前工作。
4. 此時優先執行相關測試／production build、更新 `docs/HANDOFF.md`、在功能分支 commit、push 並記錄驗證進度。交接須寫明目前狀態、已完成與未完成項目、實際驗證結果及續作方式；失敗或未執行的檢查不可標為成功。
5. 交接與保存進度的優先級高於繼續實作；完成保存與必要狀態核對前，不開啟下一個大型工作階段。
6. 每完成一個可獨立驗證的里程碑，就執行相應檢查、更新 HANDOFF、在功能分支 commit、push 並記錄驗證進度，確認保存後再接下一階段；不要等整個大型任務完成才第一次保存。
7. 發生 context compaction、資訊遺失或目前狀態不明時，必須重新從 repository 原始檔、`git status`、`git diff`（含 staged diff）、`git log` 與 `docs/HANDOFF.md` 確認實際狀態，並核對遠端 `main`，才能繼續。不得僅依對話摘要推定測試已通過、修改已完成或 commit 已推送，也不得丟棄尚未確認來源的修改。
8. 每次階段收尾最後確認 `git status` 乾淨，fetch 後核對遠端 `main` 已包含最新 commit、本地與遠端一致。若測試／build／push 或分支保護阻擋完成，保留安全且可審查的成果，記錄具體原因，不 force push、不偽稱已保存或狀態乾淨。

## 固定工作與交接流程（使用者指定）

本流程適用於整個專案展示平台及所有作品，包含 Web／後端／App 與後續搶票專案。自 2026-10-06 起，遠端 `origin/main` 是每個新工作階段的基準；不得假設本地 workspace 或上一輪功能分支已是最新版本。

1. 開始前先 `git fetch origin main`，取得遠端最新版本；不得以 reset 或強制切換覆蓋未提交修改。
2. 先閱讀遠端最新版 `docs/HANDOFF.md`（可用 `git show origin/main:docs/HANDOFF.md`），了解上一輪完成內容、待辦、已知問題與下一步。
3. 再查看 `git status`、目前 branch 與最近 commit。確認狀態正常後切換 `main` 並以 `git pull --ff-only origin main` 同步，然後才修改。若有分歧或未完成修改，先保留並查明來源，不任意丟棄。
4. 依需求閱讀 `README.md`、`PROJECT_CONTEXT.md`、`README_AI.md`、`TODO_AI.md`、`NEW_MACHINE_SETUP.md` 與相關程式。每個專案各自維護 `docs/HANDOFF.md`；一般單一作品任務仍只操作該作品，跨倉庫修改須在本次需求範圍內。
5. 每一階段完成後執行相關測試與 production build；前端包含型別檢查與 production build，Java 後端包含相應測試與 Maven package／verify；App 依自身工具鏈驗證，僅前端專案不要求後端建置。依實際範圍使用隔離資料庫驗證，不連線到其他專案或正式資料。
6. 測試與 build 成功後更新 `docs/HANDOFF.md`，至少記錄本次完成內容、重要修改檔案、測試／build 結果、尚未完成事項、已知問題與下一步建議；區分本輪實測與歷史驗證。
7. 各里程碑先在短分支保存，依上方規則審查、驗證與快轉，讓既有自動部署接手。
8. 確認重要修改皆已提交、主線已快轉或狀態已記錄，合併後本地 `main` 與遠端一致。無法完成的工作須在交接文件寫明狀態、原因與續作方式；帳密、原始敏感日誌與建置產物不得提交。若因權限或分支保護無法 push，保留可審查的 commit 並如實記錄，不擅自變更保護規則。
9. 下一輪重新從遠端 `main` 開始上述流程，不使用舊交接摘要代替最新版文件。

平台共同規範與倉庫盤點見 [PLATFORM_WORKFLOW.md](https://github.com/jackteng-dev/developer-portfolio/blob/main/docs/PLATFORM_WORKFLOW.md)。每個倉庫都保留本摘要，單獨 clone 仍需遵守；新作品初始化時加入同一規範與交接文件。若既有倉庫只有 master，先盤點歷史與部署依賴，不自行改名或建立假 main。
