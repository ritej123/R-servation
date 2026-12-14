from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from recommendations.engine.evaluation import (
    evaluate_recommender,
    write_evaluation_reports,
)


class Command(BaseCommand):
    help = "Évalue les modèles et exporte les métriques et graphiques."

    def add_arguments(self, parser):
        parser.add_argument("--k", type=int, default=10)

    def handle(self, *args, **options):
        k = options["k"]
        if k < 1:
            raise CommandError("--k doit être supérieur à zéro.")
        metrics, grid = evaluate_recommender(k=k)
        report_directory = Path(__file__).resolve().parents[2] / "reports"
        write_evaluation_reports(metrics, grid, report_directory, k=k)
        if grid.empty:
            self.stdout.write(self.style.WARNING("Aucune configuration à évaluer."))
        else:
            best = grid.iloc[0]
            self.stdout.write(
                self.style.SUCCESS(
                    f"Rapports créés dans {report_directory}. "
                    "Meilleurs poids : "
                    f"alpha={best['alpha']}, beta={best['beta']}, "
                    f"gamma={best['gamma']}, delta={best['delta']} "
                    f"(NDCG@{k}={best['ndcg_at_k']:.4f})."
                )
            )
