from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data/database/zippto.duckdb'
OUT = ROOT / 'nightowl/summary.parquet'
KEY = ['city','band','wk','arm']
RUNS = dict(eda='20261223_172442_961577', economics='20261223_183614_948393',
            business_questions='20261223_203248_466044', experiment='20261223_204917_844542',
            forecasting='20261223_224932_770230', scenarios='20261223_231922_193584')

def inventory():
    import ast
    import pyarrow.parquet as pq
    for stage, run in RUNS.items():
        folder = ROOT/'reports'/stage/run
        files = sorted(f for f in folder.rglob('*') if f.suffix in ('.csv','.parquet'))
        print(stage,run,len(files),'tables')
        if stage=='business_questions':
            for f in files:
                if f.suffix=='.csv' and 'answer' in f.stem.lower():
                    answers=pd.read_csv(f)
                    if answers.shape==(12,6):
                        print('Stage 4 reference',f.name)
                        print(answers.to_string(index=False,max_colwidth=80))
                        break
        for f in files:
            if stage in ('business_questions','forecasting','scenarios','experiment'):
                if any(k in f.stem.lower() for k in ('answer','forecast','preset','baseline','summary','policy','combined','effect')):
                    cols = pq.read_schema(f).names if f.suffix=='.parquet' else pd.read_csv(f,nrows=0).columns.tolist()
                    print(f.relative_to(folder), ', '.join(cols))
        if stage in ('forecasting','scenarios') and files:
            print('Available:',', '.join(sorted(set(f.stem for f in files)))[:1200])
    for name in ('economics','experimentation','forecasting','simulation'):
        path = ROOT/'src/zippto'/f'{name}.py'
        if not path.exists():
            print('Missing',path.name)
            continue
        for fn in ast.parse(path.read_text(encoding='utf-8-sig')).body:
            if isinstance(fn,ast.FunctionDef) and not fn.name.startswith('_'):
                print(name,fn.name,ast.unparse(fn.args) if name=='simulation' else '')

def read():
    frame = pd.read_parquet(OUT)
    if frame.duplicated(KEY).any():
        raise ValueError('Duplicate selection keys')
    return frame
