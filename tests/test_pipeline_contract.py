"""Guard against accidentally misrepresenting blocked external validations."""
import ast,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from external_gates import REQUIRED

def test_original_replication_gate_requires_actual_authors_code():
    assert 'CAFARA_number_of_requests_sweep_with_contention.py' in REQUIRED
    assert 'select_minimum_feasible_M_from_lookup.py' in REQUIRED

def test_real_sequence_adapter_has_actual_library_imports():
    source=(ROOT/'src/sequence_event_crosscheck.py').read_text()
    tree=ast.parse(source)
    imports=[n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]
    assert 'sequence.kernel.timeline' in imports
    assert 'sequence.kernel.event' in imports
    assert 'sequence.kernel.process' in imports

def test_full_pipeline_preserves_unverified_external_status():
    text=(ROOT/'src/external_gates.py').read_text()
    assert "'all_external_validated':False" in text
    assert 'EVENT_KERNEL_TEST_PASS_FULL_NETWORK_PENDING' in text
