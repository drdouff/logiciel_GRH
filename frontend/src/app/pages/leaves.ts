import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, fmt } from '../api';

interface Leave { id: number; type: string; date_debut: string; date_fin: string; jours: number; statut: string; motif: string | null; nom: string; prenom: string; matricule: string }
interface EmpLite { id: number; nom: string; prenom: string; matricule: string }

@Component({
  selector: 'app-leaves',
  imports: [FormsModule],
  template: `
    <div class="row"><h2 class="grow">Congés et permissions</h2><button class="primary" (click)="open()">Nouvelle demande</button></div>
    <div class="card table-wrap">
      <table>
        <thead><tr><th>Employé</th><th>Type</th><th>Départ</th><th>Retour</th><th>Jours ouvrés</th><th>Motif</th><th>Statut</th><th></th></tr></thead>
        <tbody>
          @for (l of rows(); track l.id) {
            <tr>
              <td>{{ l.nom }} {{ l.prenom }} <span class="muted">({{ l.matricule }})</span></td><td>{{ l.type }}</td><td>{{ f(l.date_debut) }}</td><td>{{ f(l.date_fin) }}</td><td>{{ l.jours }}</td><td>{{ l.motif || '' }}</td>
              <td><span class="pill" [class.ok]="l.statut === 'Accepté'" [class.bad]="l.statut === 'Refusé'" [class.warn]="l.statut === 'En attente'">{{ l.statut }}</span></td>
              <td class="act">
                @if (l.statut === 'En attente') {
                  <button class="primary" (click)="decide(l, 'Accepté')">Accepter</button>
                  <button class="danger" (click)="decide(l, 'Refusé')">Refuser</button>
                }
                <button class="ghost" (click)="remove(l)">Supprimer</button>
              </td>
            </tr>
          } @empty { <tr><td colspan="8" class="muted">Aucune demande enregistrée.</td></tr> }
        </tbody>
      </table>
    </div>

    @if (form(); as m) {
      <div class="back">
        <form class="card modal" (ngSubmit)="save()">
          <h3>Nouvelle demande</h3>
          <div class="grid">
            <label>Employé *<select name="emp" [(ngModel)]="m.employee_id" required>@for (e of emps(); track e.id) { <option [ngValue]="e.id">{{ e.nom }} {{ e.prenom }} ({{ e.matricule }})</option> }</select></label>
            <label>Type *<select name="type" [(ngModel)]="m.type"><option>Congé annuel</option><option>Congé maladie</option><option>Permission</option><option>Autre</option></select></label>
            <label>Date de départ *<input type="date" name="d1" [(ngModel)]="m.date_debut" required /></label>
            <label>Date de retour *<input type="date" name="d2" [(ngModel)]="m.date_fin" required /></label>
            <label>Motif<input name="motif" [(ngModel)]="m.motif" /></label>
          </div>
          <p class="muted small">Le nombre de jours ouvrés (lundi–vendredi) est calculé automatiquement.</p>
          <div class="row end"><button type="button" class="ghost" (click)="form.set(null)">Annuler</button><button class="primary">Enregistrer</button></div>
        </form>
      </div>
    }
  `,
  styles: [`.back { position: fixed; inset: 0; background: #0007; display: grid; place-items: center; z-index: 30; padding: 20px; } .modal { width: min(700px, 100%); margin: 0; }`],
})
export class Leaves implements OnInit {
  private api = inject(Api);
  rows = signal<Leave[]>([]);
  emps = signal<EmpLite[]>([]);
  form = signal<{ employee_id: number | null; type: string; date_debut: string; date_fin: string; motif: string | null } | null>(null);
  f = fmt;

  async ngOnInit() { await this.load(); }
  async load() { this.rows.set(await this.api.get<Leave[]>('/api/leaves')); }
  async open() {
    this.emps.set(await this.api.get<EmpLite[]>('/api/employees'));
    const t = new Date().toISOString().slice(0, 10);
    this.form.set({ employee_id: null, type: 'Congé annuel', date_debut: t, date_fin: t, motif: null });
  }
  async save() {
    const r = await this.api.post<{ jours: number }>('/api/leaves', this.form());
    this.form.set(null);
    this.api.notify(`Demande enregistrée (${r.jours} jour(s) ouvré(s)).`);
    await this.load();
  }
  async decide(l: Leave, statut: string) { await this.api.put(`/api/leaves/${l.id}/decision`, { statut }); await this.load(); }
  async remove(l: Leave) {
    if (!confirm('Supprimer cette demande ?')) return;
    await this.api.del(`/api/leaves/${l.id}`);
    await this.load();
  }
}
