"""
Modèles de code pour la génération déterministe de tests pytest.
Le conftest est un vrai fichier Python (runtime_conftest.py) : pas de double échappement.
"""
from pathlib import Path

CONFTEST_TEMPLATE = (Path(__file__).parent / "runtime_conftest.py").read_text(encoding="utf-8")

TEST_FILE_HEADER_TEMPLATE = '''# Tests pytest générés automatiquement pour la ressource '{resource}'.
# API : {api_title} (v{api_version})
import pytest
'''

TEST_FUNCTION_TEMPLATE = '''
{markers}
def {func_name}(execute_scenario, validate_response):
    {doc_repr}
    response = execute_scenario(
        method={method_repr},
        path_template={path_repr},
        path_params={path_params_repr},
        query_params={query_params_repr},
        headers={headers_repr},
        body={body_repr},
        requires_auth={requires_auth_repr},
        content_type={content_type_repr},
    )
    validate_response(
        response,
        expected_status={expected_status},
        expected_schema={expected_schema_repr},
    )
'''
