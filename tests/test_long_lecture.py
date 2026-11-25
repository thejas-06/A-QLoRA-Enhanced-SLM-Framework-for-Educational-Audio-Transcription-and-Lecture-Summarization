"""Long-lecture behavior tested without microphone use or inference on user history."""
import json
import tempfile
import unittest
from copy import deepcopy
from unittest.mock import Mock, patch
from core.llm_client import LLMResult, query_llm_result
from core.token_budget import TokenBudget
from core.source_notes import source_batches, PROMPT, OUTPUT_TOKENS
from core.lecture_synthesis import finalize_lecture, select_overview, reconcile
from core.lecture_organization import assignment_fields, build_assignments
from core.summary_cache import SummaryCache
from ml_pipeline.long_lecture_acceptance import fixture


def point(i, text, topic='Transactions', kind='explanation', assignment=None):
    return {'claim_id': f'point-{i:03d}', 'text': text, 'topic': topic, 'kind': kind,
            'assignment': assignment, 'status': 'source_attached',
            'evidence': [{'segment_id': f'seg-{i:05d}', 'start': i*60, 'end': i*60+30, 'quote': text}]}


class LongLectureTests(unittest.TestCase):
    def test_late_correction_gets_its_own_extraction_batch(self):
        rows = fixture(15)
        batches = source_batches(rows, token_budget=TokenBudget())
        final = batches[-1]
        self.assertEqual([r['segment_id'] for r in final], [rows[-1]['segment_id']])
        self.assertIn('Monday at 10 AM', final[0]['text'])
        self.assertEqual(batches[0][0]['segment_id'], rows[0]['segment_id'])

    def test_duration_equivalent_text_is_partitioned_without_lost_words_or_over_budget_requests(self):
        budget = TokenBudget()
        for minutes in (15, 30, 60):
            with self.subTest(minutes=minutes):
                rows = fixture(minutes)
                batches = source_batches(rows, token_budget=budget)
                self.assertEqual(sum(len(r['text'].split()) for r in rows), minutes*120)
                self.assertGreater(len(batches), 1)
                rebuilt = {r['segment_id']: '' for r in rows}
                for batch in batches:
                    self.assertTrue(budget.fits(PROMPT.format(source=json.dumps(batch, ensure_ascii=False)), OUTPUT_TOKENS))
                    for r in batch:
                        rebuilt[r['segment_id']] += r['text']
                self.assertEqual(rebuilt, {r['segment_id']: r['text'] for r in rows})

    @patch('core.llm_client.requests.post')
    def test_over_budget_request_is_rejected_before_network(self, post):
        with self.assertRaisesRegex(RuntimeError, 'context budget'):
            query_llm_result('x ' * 10000, budget=TokenBudget(), options={'num_predict': 1600})
        post.assert_not_called()

    def test_far_apart_correction_removes_earlier_claim_and_preserves_other_task(self):
        before = point(1, 'Transfer tests are due Friday.', kind='assignment', assignment={
            'task': 'transfer tests', 'owner': 'Leela', 'deadline': 'Friday', 'state': 'assigned', 'clears': []})
        middle = [point(i, f'An index example {i} uses storage.', 'Indexes') for i in range(2, 40)]
        other = point(40, 'Ravi submits recovery report Tuesday.', 'Recovery', 'assignment', {
            'task': 'recovery report', 'owner': 'Ravi', 'deadline': 'Tuesday', 'state': 'assigned', 'clears': []})
        after = point(41, 'Correction: Asha submits transfer tests Monday, replacing Friday.', kind='correction', assignment={
            'task': 'transfer tests', 'owner': 'Asha', 'deadline': 'Monday', 'state': 'assigned', 'clears': []})
        calls = []
        def respond(prompt, **kwargs):
            calls.append(prompt)
            if 'EARLIER:' in prompt:
                earlier = json.loads(prompt.split('EARLIER: ')[1])
                return LLMResult(json.dumps({'supersedes': ['point-001'] if any(p['claim_id']=='point-001' for p in earlier) else [],
                                            'conflicts': []}), {'done_reason': 'stop'})
            choices = json.loads(prompt.split('POINTS: ')[1])
            return LLMResult(json.dumps({'selected_ids': [p['claim_id'] for p in choices[:min(7,max(1,len(choices)//2))]]}), {'done_reason': 'stop'})
        document = {'sections': [{'points': [before,*middle,other,after], 'uncertainties': []}], 'generation_calls': []}
        final = finalize_lecture(document, TokenBudget(), None, respond)
        self.assertNotIn('point-001', [p['claim_id'] for s in final['sections'] for p in s['points']])
        self.assertTrue(any('point-001' in p and 'point-041' in p for p in calls))
        tasks = {a['task']: a for a in final['assignments']}
        self.assertEqual((tasks['transfer tests']['owner'], tasks['transfer tests']['deadline']), ('Asha','Monday'))
        self.assertEqual(tasks['recovery report']['deadline'], 'Tuesday')
        self.assertLessEqual(len(final['overview_ids']), 7)
        self.assertTrue(all(TokenBudget().fits(p,320) for p in calls))

    def test_unspecified_update_fields_preserve_old_values_and_explicit_removal_clears_them(self):
        initial = point(1,'task',assignment={'task':'write tests','owner':'Asha','deadline':'Friday','state':'assigned','clears':[]})
        second = point(2,'update',assignment={'task':'write tests','owner':None,'deadline':'Monday','state':'assigned','clears':[]})
        third = point(3,'cancel date',assignment={'task':'write tests','owner':None,'deadline':None,'state':'assigned','clears':['deadline']})
        records = build_assignments([initial,second,third],{'point-001':'point-002','point-002':'point-003'})
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]['owner'],'Asha')
        self.assertIsNone(records[0]['deadline'])
        self.assertEqual(records[0]['field_sources']['owner'],'point-001')

    def test_invented_owner_or_deadline_is_not_in_assignment_table(self):
        p = point(1, 'Write query tests. Nobody has a deadline yet.')
        result = assignment_fields({'task':'Write query tests','owner':'Asha','deadline':'Friday','state':'assigned','clears':[]},p)
        self.assertIsNone(result['owner'])
        self.assertIsNone(result['deadline'])
        self.assertEqual(p['status'],'needs_review')

    def test_overview_hierarchy_never_accepts_unknown_or_superseded_ids(self):
        points = [point(i, 'Useful lecture fact ' * 12 + str(i)) for i in range(1,100)]
        query = Mock(return_value=LLMResult('{"selected_ids":["invented"]}',{'done_reason':'stop'}))
        with self.assertRaisesRegex(RuntimeError,'invalid point'):
            select_overview(points,TokenBudget(),None,query,{'generation_calls':[]},None)

    def test_cache_survives_reopen_and_invalidates_weights_prompt_and_options(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = SummaryCache('test:latest','v1',root=directory,digest='weights1')
            key = cache.key('source',{}, {'num_predict':100})
            cache.put(key, {'points':[]}, {'model':'test'})
            reopened = SummaryCache('test:latest','v1',root=directory,digest='weights1')
            self.assertEqual(reopened.get(key)['data'],{'points':[]})
            self.assertNotEqual(key,reopened.key('changed',{}, {'num_predict':100}))
            self.assertNotEqual(key,reopened.key('source',{}, {'num_predict':200}))
            other = SummaryCache('test:latest','v1',root=directory,digest='weights2')
            self.assertIsNone(other.get(other.key('source',{}, {'num_predict':100})))
