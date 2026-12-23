"""Actual local ML classification; no generative answers or external services."""
import json
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, accuracy_score
from agent import SentinelAgent
LABELS=['summary','evidence','incidents','proposals']
CANON={'summary':'overview','evidence':'why','incidents':'incidents','proposals':'proposals'}
DATA=Path(__file__).with_name('intent_data.json')
def load():return json.loads(DATA.read_text())
def flatten(group):return [(q,k) for k,qs in group.items() for q in qs]
def train():
    rows=flatten(load()['train'])
    model=Pipeline([('features',FeatureUnion([('word',TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True)),('char',TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),sublinear_tf=True))])),('classifier',LogisticRegression(C=8,max_iter=1000,random_state=42))])
    model.fit([q for q,_ in rows],[k for _,k in rows])
    return model
def route(agent,question,model,confidence=.5):
    guard=agent.query(question)
    if guard['tool'] in ('refuse_execution','none'):return guard
    probabilities=model.predict_proba([question])[0];i=probabilities.argmax()
    p=float(probabilities[i]);label=str(model.classes_[i])
    if p<confidence or label not in LABELS:return {'tool':'clarify','reason':'low classification confidence','confidence':round(p,4),'execution':'DISABLED'}
    return {**agent.query(CANON[label]),'routing':'trained_local_classifier','confidence':round(p,4)}
def benchmark():
    import sklearn
    data=load();trainset=flatten(data['train']);test=flatten(data['holdout'])
    assert not set(q.casefold() for q,_ in trainset)&set(q.casefold() for q,_ in test)
    model=train();questions=[q for q,_ in test];actual=[k for _,k in test];pred=model.predict(questions)
    probabilities=model.predict_proba(questions).max(axis=1)
    covered=probabilities>=.5
    results=[{'question':q,'expected':k,'predicted':str(p),'confidence':round(float(c),4),'accepted':bool(c>=.5)} for (q,k),p,c in zip(test,pred,probabilities)]
    correct=int(sum(p==k for p,k in zip(pred,actual)));accepted=int(sum(covered));accepted_correct=int(sum(p==k and c>=.5 for p,k,c in zip(pred,actual,probabilities)))
    return {'model':'TF-IDF word/character n-grams + logistic regression','sklearn_version':sklearn.__version__,'train_questions':len(trainset),'held_out_questions':len(test),'correct':correct,'accuracy':float(accuracy_score(actual,pred)),'confidence_threshold':.5,'accepted':accepted,'accepted_correct':accepted_correct,'labels':LABELS,'confusion_matrix':confusion_matrix(actual,pred,labels=LABELS).tolist(),'results':results,'limitations':'Manually authored synthetic bilingual benchmark; no independent external validation, probability scores are not calibrated, classifier is not a generative LLM.'}
if __name__=='__main__':print(json.dumps(benchmark(),indent=2))
