from backend.retrieval import lexical_search
from evaluation.run import retrieval_metrics

def test_retrieval_evaluation_counts_correct_matches():
    result=retrieval_metrics(lexical_search,[{'id':'one','question':'fraude cambio pago','relevant':['POL-01']}],k=3)
    assert result['mean_recall_at_k']==1

def test_no_results_for_unrelated_lexical_query():
    assert lexical_search('xyzquuxunrelated') == []

def test_negative_queries_are_reported_separately():
    from evaluation.run import retrieval_metrics
    result=retrieval_metrics(lambda query,k:[], [{'id':'n','question':'irrelevante','relevant':[]}])
    assert result['negative_abstention_rate']==1
    assert result['mean_recall_at_k'] is None
