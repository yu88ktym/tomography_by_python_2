

if __name__ == "__main__":
    from src.services.manual_input_settings import ManualInputSettings
    from settings import Settings
    settings = ManualInputSettings(settings_repository=None)
    settings = settings.get_settings()
    Settings(settings)
    
    # 設定をTomographyServiceに渡す
    from src.services.tomography_service import TomographyService
    tomography_service = TomographyService(settings)
    
    # トモグラフィー処理を実行
    tomography_service.run()
    
    # 結果の保存
    tomography_service.save_results()
