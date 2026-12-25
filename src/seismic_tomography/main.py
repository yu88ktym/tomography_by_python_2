from law_data_reader.law_data_reader import \
    EarthquakesMockReader, \
    PickingMockReader, \
    ObservationsMockReader, \
    GeomodelMockReader

from init_setting.read_tomography_data import read_tomography_data
from init_setting.make_raypathes import make_raypathes
from ray_tracing.ray_tracer import RayTracer
from ray_tracing.solver.mock_solver import MockSolver

def main():
    
    # 1. 初期設定
    ## 1.1 モデルパラメータの読み込み
    pass

    ## 1.2 ローデータの読み込み
    ### 読み取り先の定義
    earthquakes_reader = EarthquakesMockReader()
    pickings_reader = PickingMockReader()
    observations_reader = ObservationsMockReader()
    geomodel_reader = GeomodelMockReader()
    
    ### 地震、観測点、地形（境界・速度）モデルを読み込む
    earthquakes, pickings, observations, geomodel = read_tomography_data(
        earthquakes_reader = earthquakes_reader,
        pickings_reader = pickings_reader,
        observations_reader = observations_reader,
        geomodel_reader = geomodel_reader
    )
    
    ### 波線を作成
    raypathes = make_raypathes(earthquakes, pickings, observations)
    
    # 2. 波線追跡
    solver = MockSolver()
    tracer = RayTracer(raypathes, geomodel, solver)
    result = tracer.trace()
    
    # 結果を表示
    print(result.results)
    

if __name__ == "__main__":
    main()
