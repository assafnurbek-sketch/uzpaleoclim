"""Synthetic retrieval benchmark; never certifies scientific accuracy."""
import argparse
import json
import numpy as np
from archaeomind.phase3a_intelligence import expand_query

# Authored fixtures, not quotations from books.
CASES = [
("Qadimgi sug'orish tizimi", "Древнее орошение обеспечивало поля водой."),
("Tuproq sho'rlanishi", "Засоление почвы снижало урожайность."),
("Madaniy qatlam", "Культурный слой содержал остатки жилищ."),
("Qadimgi iqlim", "Палеоклимат региона изучен по природным архивам."),
("Dendroxronologiya", "Дендрохронология использует годичные кольца деревьев."),
("Qabriston", "Некрополь расположен за пределами поселения."),
("Kuygan urug'", "Обугленное семя обнаружено в заполнении ямы."),
("Daryo suv sarfi", "Расход воды реки менялся по сезонам."),
("Mudofaa devori", "Оборонительная стена построена из сырцового кирпича."),
("Sopol idish", "Керамический сосуд найден в жилище."),
("Qanqa", "Канка является древним городищем."),
("Axsikent", "Ахсикент расположен в Ферганской долине."),
("Древнее земледелие", "Qadimgi dehqonchilik vohada rivojlangan."),
("Тупроқ шўрланиши", "Soil salinization affected agricultural land."),
("Radiokarbon sanalash", "Radiocarbon dating estimates the age of organic material."),
("Gul changi", "Pollen preserved in sediment indicates vegetation changes."),
]
def evaluate(encode):
    docs=[d for _,d in CASES]+["Современный автобус отправляется утром.", "The computer screen is bright."]
    def vectors(items):
        a=np.asarray(encode(items),dtype=float)
        if a.ndim!=2 or len(a)!=len(items) or not np.isfinite(a).all() or np.any(np.linalg.norm(a,axis=1)==0):
            raise ValueError("Invalid embeddings")
        return a/np.linalg.norm(a,axis=1,keepdims=True)
    corpus=vectors(docs)
    out={}
    for mode in ("original","expanded"):
        queries=[q if mode=="original" else expand_query(q) for q,_ in CASES]
        scores=vectors(queries)@corpus.T
        ranks=[int(np.where(np.argsort(-s,kind="stable")==i)[0][0])+1 for i,s in enumerate(scores)]
        out[mode]={"recall_at_1":sum(r==1 for r in ranks)/len(ranks),"recall_at_5":sum(r<=5 for r in ranks)/len(ranks),"mrr":sum(1/r for r in ranks)/len(ranks),"ranks":ranks}
    return {"status":"NOT_VALIDATED_SYNTHETIC_ONLY","cases":len(CASES),"metrics":out}
def main():
    from archaeomind.phase3a_local import BGE
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument("--bge",type=Path,required=True)
    p.add_argument("--device",default="cpu")
    a=p.parse_args()
    print(json.dumps(evaluate(BGE(a.bge,a.device).encode),indent=2))
if __name__=="__main__": main()
