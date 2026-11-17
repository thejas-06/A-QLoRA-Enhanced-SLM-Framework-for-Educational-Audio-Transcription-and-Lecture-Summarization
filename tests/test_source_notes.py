"""References must resolve to the exact generation input, even when models invent citations."""
import json
import unittest
from copy import deepcopy
from unittest.mock import patch
from core.llm_client import LLMResult
from core.source_notes import (checked_section, generate_source_notes, source_batches,
                               render_source_notes, SOURCE_BYTES)
from core.revisions import source_hash
from core.summarizer import summarize_transcript


class SourceNotesTests(unittest.TestCase):
    def test_assignment_fields_include_adjacent_supplied_sentence(self):
        rows = [dict(segment_id='seg-00001',start=0,end=12,
                     text='Asha must implement transfer tests. Submit on Monday.')]
        data = {'topic':'Project','points':[{'text':'Asha must implement transfer tests.',
            'kind':'assignment','topic':'Project','assignment':{'task':'implement transfer tests','owner':'Asha',
            'deadline':'Monday','state':'assigned','clears':[]},
            'evidence':[{'segment_id':'seg-00001','quote':'Asha must implement transfer tests.'}]}],
            'takeaway_index':0,'uncertainties':[]}
        section = checked_section(data,rows,{r['segment_id']:r for r in rows})
        p = section['points'][0]
        self.assertEqual(p['assignment']['deadline'],'Monday')
        self.assertIn('Monday',p['evidence'][0]['quote'])
        self.assertEqual(p['status'],'source_attached')
        partial = [dict(rows[0],text='Asha must implement transfer tests.')]
        p = checked_section(data,partial,{r['segment_id']:r for r in rows})['points'][0]
        self.assertIsNone(p['assignment']['deadline'])
        self.assertEqual(p['status'],'needs_review')

    def setUp(self):
        self.rows = [dict(segment_id='seg-00001', start=71, end=81,
            text='A single word does not need quotes. Multiple words need quotes or underscores.')]
        self.data = {'topic': 'Alias names', 'points': [{'text': 'One word does not require quotes.',
            'evidence': [{'segment_id': 'seg-00001', 'quote': 'A single word does not need quotes.'}]}],
            'takeaway_index': 0, 'uncertainties': []}

    def test_matching_quote_is_attached_but_not_called_verified(self):
        section = checked_section(self.data, self.rows, {r['segment_id']: r for r in self.rows})
        point = section['points'][0]
        self.assertEqual(point['status'], 'source_attached')
        self.assertEqual(point['evidence'][0]['start'], 71)
        self.assertNotIn('confidence', point)

    def test_invented_reference_and_inverted_quote_are_flagged(self):
        for ref in ({'segment_id': 'seg-99999', 'quote': 'A single word does not need quotes.'},
                    {'segment_id': 'seg-00001', 'quote': 'A single word needs quotes.'},
                    {'segment_id': 'seg-00001', 'quote': ' '}):
            data = deepcopy(self.data)
            data['points'][0]['evidence'] = [ref]
            section = checked_section(data, self.rows, {r['segment_id']: r for r in self.rows})
            self.assertEqual(section['points'][0]['status'], 'needs_review')
            self.assertEqual(section['points'][0]['evidence'], [])

    def test_valid_quote_does_not_hide_another_invalid_citation(self):
        data = deepcopy(self.data)
        data['points'][0]['evidence'].append({'segment_id': 'fake', 'quote': 'fake'})
        point = checked_section(data, self.rows, {r['segment_id']: r for r in self.rows})['points'][0]
        self.assertEqual(len(point['evidence']), 1)
        self.assertEqual(point['status'], 'needs_review')

    def test_batches_preserve_text_and_bound_unicode_sources(self):
        rows = [dict(self.rows[0], text=('database 数据库 ' * 2000)),
                dict(segment_id='seg-00002', start=90, end=95, text='Correction: Monday, not Friday.')]
        batches = source_batches(rows)
        self.assertGreater(len(batches), 1)
        self.assertTrue(all(len(json.dumps(b, ensure_ascii=False).encode('utf-8')) <= SOURCE_BYTES for b in batches))
        reconstructed = ''.join(r['text'] for b in batches for r in b if r['segment_id'] == 'seg-00001')
        self.assertEqual(reconstructed, rows[0]['text'])
        self.assertEqual(batches[-1][-1]['text'], rows[-1]['text'])

    @patch('core.source_notes.query_llm_result')
    def test_real_pipeline_retains_hash_and_portable_citations(self, query):
        self.rows[0]['text'] += ' ' + 'This lecture discusses naming and clear examples. ' * 4
        query.return_value = LLMResult(json.dumps(self.data), {'done_reason': 'stop', 'eval_count': 99})
        text = self.rows[0]['text']
        evidence = []
        summary = summarize_transcript(text, segments=self.rows, evidence_callback=evidence.append)
        self.assertEqual(evidence[0]['source_hash'], source_hash(text, self.rows))
        self.assertIn('seg-00001 (00:01:11–00:01:21)', summary)
        self.assertIn('point-001', summary)
        self.assertEqual(query.call_count, 1)
        self.assertIn('schema', query.call_args.kwargs)

    @patch('core.source_notes.query_llm_result')
    def test_source_mismatch_stops_before_inference(self, query):
        with self.assertRaisesRegex(RuntimeError, 'differ'):
            generate_source_notes('Wrong text', self.rows)
        query.assert_not_called()

    @patch('core.source_notes.query_llm_result')
    def test_invalid_or_truncated_json_is_not_published(self, query):
        for result in (LLMResult('{broken', {'done_reason': 'stop'}),
                       LLMResult(json.dumps(self.data), {'done_reason': 'length'})):
            query.return_value = result
            with self.assertRaises(RuntimeError):
                generate_source_notes(self.rows[0]['text'], self.rows)

    def test_takeaway_cannot_introduce_another_claim(self):
        data = dict(self.data, takeaway_index=4)
        with self.assertRaises(RuntimeError):
            checked_section(data, self.rows, {r['segment_id']: r for r in self.rows})
