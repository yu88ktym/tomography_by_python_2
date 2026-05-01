# DDD Documents

このフォルダは、src 配下の主要ドメインオブジェクトと、EarthModel の今後の API 方針を理解するための補助資料です。

- [earth_model_api_design.md](earth_model_api_design.md)
  EarthModel を NumPy 中心に再設計する場合の API 形、設計意図、段階的な移行方針を整理しています。
- [domain_usecase_overview.md](domain_usecase_overview.md)
  ray_path 系と earth_model 系の構造図、クラス責務、実際のユースケースのシーケンス図をまとめています。

利用の順序としては、最初に domain_usecase_overview を読み、次に earth_model_api_design を読むと流れが追いやすいです。
