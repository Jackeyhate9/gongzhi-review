# Open Source Audit

No external source code has been copied into this repository.

| Project | URL | Version | License | Adoption | Copied Code | Risk |
| --- | --- | --- | --- | --- | --- | --- |
| FastAPI | https://github.com/fastapi/fastapi | runtime dependency | MIT | Web API dependency | No | Verify dependency notices before redistribution |
| Pydantic | https://github.com/pydantic/pydantic | runtime dependency | MIT | Schema validation | No | Verify dependency notices before redistribution |
| Jinja2 | https://github.com/pallets/jinja | runtime dependency | BSD-3-Clause | HTML report rendering | No | Verify dependency notices before redistribution |
| PyMuPDF | https://github.com/pymupdf/PyMuPDF | runtime dependency | AGPL-3.0 or commercial license | PDF text extraction | No | License must be reviewed before commercial redistribution |
| ezdxf | https://github.com/mozman/ezdxf | runtime dependency | MIT | DXF modelspace extraction | No | Verify dependency notices before redistribution |
| Pillow | https://github.com/python-pillow/Pillow | runtime dependency | MIT-CMU | Image metadata extraction | No | Verify dependency notices before redistribution |
| React | https://github.com/facebook/react | npm dependency | MIT | Frontend UI | No | Verify dependency notices before redistribution |
| Vite | https://github.com/vitejs/vite | npm dependency | MIT | Frontend build tooling | No | Verify dependency notices before redistribution |
| TypeScript | https://github.com/microsoft/TypeScript | npm dependency | Apache-2.0 | Frontend type checking | No | Verify dependency notices before redistribution |

Reference projects listed in the goal are not copied. They may be studied later after license verification.

## Goal Reference Projects Checked 2026-07-03

These repositories were reviewed as architecture references only. No source code, assets, examples, or data were copied into this MVP.

| Project | URL | Observed license/status | Intended use | Adoption decision |
| --- | --- | --- | --- | --- |
| jeremylongshore/cad-ai-agent | https://github.com/jeremylongshore/cad-ai-agent | GitHub search result reports MIT license | Study drawing-intelligence workflow, upload flow, provider abstraction, RFI/issue patterns | Reference only; no copied code |
| opensource-construction/model-checker | https://github.com/opensource-construction/model-checker | README reports Apache License 2.0 | Study IFC/model-checker issue-reporting patterns | Reference only; no copied code |
| IfcOpenShell/IfcOpenShell | https://github.com/IfcOpenShell/IfcOpenShell | Project describes IfcOpenShell as LGPL; docs note LGPL-3.0-or-later for core libraries with GPL exceptions for Bonsai/IfcSverchok | Future optional IFC parser adapter | Not bundled; optional future dependency requires license review |
| datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction | https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction | GitHub page reports MIT license | Study construction-agent workflow organization | Reference only; no copied skill content |
| buildingSMART/validate | https://github.com/buildingSMART/validate | License not adopted in MVP; related buildingSMART validation components should be checked per repo before integration | Study IFC syntax/schema validation service architecture | Reference only; no copied code |

Release note: dependency license compatibility must be re-reviewed before any public binary/commercial redistribution, especially PyMuPDF and any future IfcOpenShell integration.
