# 0.10.50: isolated qualification comparison

Two extra synthetic request types: stamp and qualified. Both use a native ON_CREATE Update Record to set an Administrator-only synthetic marker to Created By, and then the same current-user native probe process. Only the AFTER_CREATE qualification differs. No meeting rules, permissions, Java or data model are changed. Runtime verification in Helix is pending.
