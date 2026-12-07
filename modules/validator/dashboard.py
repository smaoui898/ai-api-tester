"""
Générateur de tableau de bord HTML autonome (sans dépendance externe) pour le Module 5.
"""
import html
from .models import ValidationMetrics


def _esc(val: object) -> str:
    return html.escape(str(val or ""))


def render_html_dashboard(metrics: ValidationMetrics) -> str:
    """Génère un rapport HTML complet des métriques et de la couverture OpenAPI."""
    cat_rows = []
    for cat, stats in sorted(metrics.by_category.items()):
        rate = round((stats.passed / stats.total) * 100, 1) if stats.total else 0.0
        cat_rows.append(
            f"<tr>"
            f"<td><span class='badge badge-cat'>{_esc(cat)}</span></td>"
            f"<td>{stats.total}</td>"
            f"<td class='ok'>{stats.passed}</td>"
            f"<td class='ko'>{stats.failed}</td>"
            f"<td>{stats.skipped}</td>"
            f"<td>{rate}%</td>"
            f"</tr>"
        )

    disc_rows = []
    for d in metrics.discrepancies:
        disc_rows.append(
            f"<tr>"
            f"<td><code>{_esc(d.method)} {_esc(d.endpoint)}</code></td>"
            f"<td>{_esc(d.test_name)}</td>"
            f"<td><span class='badge badge-ko'>{_esc(d.issue_type)}</span></td>"
            f"<td>{_esc(d.expected_status)} → {_esc(d.actual_status)}</td>"
            f"<td>{_esc(d.details)}</td>"
            f"</tr>"
        )
    if not disc_rows:
        disc_rows.append(
            "<tr><td colspan='5' class='empty'>Aucun écart détecté avec le contrat OpenAPI.</td></tr>"
        )

    ep_rows = []
    for ep in metrics.endpoint_coverage:
        status_badge = (
            "<span class='badge badge-ok'>Testé</span>"
            if ep.tested
            else "<span class='badge badge-muted'>Non testé</span>"
        )
        cats = ", ".join(ep.categories_covered) if ep.categories_covered else "—"
        tags = ", ".join(ep.tags) if ep.tags else "—"
        ep_rows.append(
            f"<tr>"
            f"<td><span class='method method-{_esc(ep.method.lower())}'>{_esc(ep.method)}</span></td>"
            f"<td><code>{_esc(ep.path)}</code></td>"
            f"<td>{_esc(tags)}</td>"
            f"<td>{status_badge}</td>"
            f"<td>{ep.tests_total} ({ep.tests_passed} OK / {ep.tests_failed} KO)</td>"
            f"<td>{_esc(cats)}</td>"
            f"</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Dashboard Tests API — {_esc(metrics.api_title)}</title>
  <style>
    :root {{
      --bg: #0f172a; --card: #1e293b; --border: #334155;
      --text: #f8fafc; --muted: #94a3b8;
      --ok: #22c55e; --ko: #ef4444; --warn: #f59e0b; --accent: #38bdf8;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; padding: 24px; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg); color: var(--text); line-height: 1.5;
    }}
    .container {{ max-width: 1200px; margin: 0 auto; }}
    header {{ margin-bottom: 24px; border-bottom: 1px solid var(--border); padding-bottom: 16px; }}
    h1 {{ margin: 0 0 6px; font-size: 1.6rem; }}
    .meta {{ color: var(--muted); font-size: 0.9rem; }}
    .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 16px; margin-bottom: 24px; }}
    .card {{
      background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px;
    }}
    .kpi-label {{ color: var(--muted); font-size: 0.85rem; margin-bottom: 6px; }}
    .kpi-value {{ font-size: 1.8rem; font-weight: 700; color: var(--accent); }}
    .kpi-sub {{ font-size: 0.8rem; color: var(--muted); margin-top: 4px; }}
    h2 {{ font-size: 1.15rem; margin: 24px 0 12px; }}
    table {{ width: 100%; border-collapse: collapse; background: var(--card); border-radius: 10px; overflow: hidden; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: left; font-size: 0.88rem; }}
    th {{ background: #0b1220; color: var(--muted); font-weight: 600; }}
    code {{ background: #0b1220; padding: 2px 6px; border-radius: 4px; font-size: 0.84rem; }}
    .ok {{ color: var(--ok); font-weight: 600; }}
    .ko {{ color: var(--ko); font-weight: 600; }}
    .empty {{ text-align: center; color: var(--muted); padding: 18px; }}
    .badge {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.75rem; font-weight: 600; }}
    .badge-ok {{ background: rgba(34, 197, 94, 0.15); color: var(--ok); }}
    .badge-ko {{ background: rgba(239, 68, 68, 0.15); color: var(--ko); }}
    .badge-muted {{ background: rgba(148, 163, 184, 0.15); color: var(--muted); }}
    .badge-cat {{ background: rgba(56, 189, 248, 0.15); color: var(--accent); }}
    .method {{ display: inline-block; padding: 2px 7px; border-radius: 4px; font-size: 0.75rem; font-weight: 700; }}
    .method-get {{ background: #0369a1; }} .method-post {{ background: #15803d; }}
    .method-put {{ background: #b45309; }} .method-patch {{ background: #7c3aed; }}
    .method-delete {{ background: #b91c1c; }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>Tableau de Bord — {_esc(metrics.api_title)} (v{_esc(metrics.api_version)})</h1>
      <div class="meta">Cible : {_esc(metrics.api_base_url)} | Généré le : {_esc(metrics.generated_at)}</div>
    </header>

    <section class="kpis">
      <div class="card">
        <div class="kpi-label">Taux de réussite</div>
        <div class="kpi-value">{metrics.pass_rate_pct}%</div>
        <div class="kpi-sub">{metrics.passed} PASSED / {metrics.failed} FAILED / {metrics.skipped} SKIPPED (Total {metrics.total_tests})</div>
      </div>
      <div class="card">
        <div class="kpi-label">Couverture des endpoints</div>
        <div class="kpi-value">{metrics.endpoint_coverage_pct}%</div>
        <div class="kpi-sub">{metrics.tested_endpoints} testés sur {metrics.total_openapi_endpoints} endpoints OpenAPI</div>
      </div>
      <div class="card">
        <div class="kpi-label">Conformité OpenAPI (Schémas)</div>
        <div class="kpi-value">{metrics.contract_compliance_pct}%</div>
        <div class="kpi-sub">{metrics.schema_compliant_count}/{metrics.schemas_validated} schémas JSON valides | {metrics.server_5xx_count} erreurs 5xx</div>
      </div>
      <div class="card">
        <div class="kpi-label">Temps de réponse moyen</div>
        <div class="kpi-value">{metrics.avg_response_time_ms} ms</div>
        <div class="kpi-sub">Max : {metrics.max_response_time_ms} ms</div>
      </div>
    </section>

    <h2>Répartition par catégorie</h2>
    <table>
      <thead><tr><th>Catégorie</th><th>Total</th><th>PASSED</th><th>FAILED</th><th>SKIPPED</th><th>Réussite</th></tr></thead>
      <tbody>{"".join(cat_rows) or "<tr><td colspan='6' class='empty'>Aucune donnée</td></tr>"}</tbody>
    </table>

    <h2>Écarts de contrat &amp; anomalies détectés ({len(metrics.discrepancies)})</h2>
    <table>
      <thead><tr><th>Endpoint</th><th>Test</th><th>Type</th><th>Statut (Attendu → Réel)</th><th>Détails</th></tr></thead>
      <tbody>{"".join(disc_rows)}</tbody>
    </table>

    <h2>Couverture détaillée des endpoints OpenAPI</h2>
    <table>
      <thead><tr><th>Méthode</th><th>Endpoint</th><th>Tag</th><th>Statut</th><th>Tests</th><th>Catégories</th></tr></thead>
      <tbody>{"".join(ep_rows)}</tbody>
    </table>
  </div>
</body>
</html>
"""
