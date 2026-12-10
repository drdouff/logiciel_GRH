import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, fmt } from '../api';

interface Contract { id: number; employee_id: number; type: string; date_debut: string; date_fin: string | null; notes: string | null; nom: string; prenom: string; matricule: string }
interface EmpLite { id: number; nom: string; prenom: string; matricule: string }

@Component({
  selector: 'app-contracts',
  imports: [FormsModule],
  template: `
    <div class="row"><h2 class="grow">Contrats</h2><button class="primary" (click)="open()">Nouveau contrat</button></div>
    <div class="card table-wrap">
      <table>
        <thead><tr><th>Employé</th><th>Type</th><th>Début</th><th>Fin</th><th>État</th><th>Notes</th><th></th></tr></thead>
        <tbody>
          @for (c of rows(); track c.id) {
            <tr>
              <td>{{ c.nom }} {{ c.prenom }} <span class="muted">({{ c.matricule }})</span></td><td>{{ c.type }}</td><td>{{ f(c.date_debut) }}</td><td>{{ c.date_fin ? f(c.date_fin) : 'Indéterminée' }}</td>
              <td>
                @if (!c.date_fin) { <span class="pill ok">En cours</span> }
                @else if (c.date_fin < today) { <span class="pill bad">Expiré</span> }
                @else if (c.date_fin <= soon) { <span class="pill warn">Expire bientôt</span> }
                @else { <span class="pill ok">En cours</span> }
              </td>
              <td>{{ c.notes || '' }}</td>
              <td class="act"><button class="danger" (click)="remove(c)">Supprimer</button></td>
            </tr>
          } @empty { <tr><td colspan="7" class="muted">Aucun contrat enregistré.</td></tr> }
        </tbody>
      </table>
    </div>

    @if (form(); as m) {
      <div class="back">
        <form class="card modal" (ngSubmit)="save()">
          <h3>Nouveau contrat</h3>
          <div class="grid">
            <label>Employé *<select name="emp" [(ngModel)]="m.employee_id" required>@for (e of emps(); track e.id) { <option [ngValue]="e.id">{{ e.nom }} {{ e.prenom }} ({{ e.matricule }})</option> }</select></label>
            <label>Type *<select name="type" [(ngModel)]="m.type"><option>CDI</option><option>CDD</option><option>Stage</option><option>Prestation</option><option>Autre</option></select></label>
            <label>Date de début *<input type="date" name="d1" [(ngModel)]="m.date_debut" required /></label>
            <label>Date de fin (vide = indéterminée)<input type="date" name="d2" [(ngModel)]="m.date_fin" /></label>
            <label>Notes<input name="notes" [(ngModel)]="m.notes" /></label>
          </div>
          <div class="row end"><button type="button" class="ghost" (click)="form.set(null)">Annuler</button><button class="primary">Enregistrer</button></div>
        </form>
      </div>
    }
  `,
  styles: [`.back { position: fixed; inset: 0; background: #0007; display: grid; place-items: center; z-index: 30; padding: 20px; } .modal { width: min(700px, 100%); margin: 0; }`],
})
export class Contracts implements OnInit {
  private api = inject(Api);
  rows = signal<Contract[]>([]);
  emps = signal<EmpLite[]>([]);
  form = signal<{ employee_id: number | null; type: string; date_debut: string; date_fin: string | null; notes: string | null } | null>(null);
  f = fmt;
  today = new Date().toISOString().slice(0, 10);
  soon = new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10);

  async ngOnInit() { await this.load(); }
  async load() { this.rows.set(await this.api.get<Contract[]>('/api/contracts')); }
  async open() {
    this.emps.set(await this.api.get<EmpLite[]>('/api/employees'));
    this.form.set({ employee_id: null, type: 'CDI', date_debut: this.today, date_fin: null, notes: null });
  }
  async save() {
    await this.api.post('/api/contracts', this.form());
    this.form.set(null);
    this.api.notify('Contrat enregistré.');
    await this.load();
  }
  async remove(c: Contract) {
    if (!confirm('Supprimer ce contrat ?')) return;
    await this.api.del(`/api/contracts/${c.id}`);
    await this.load();
  }
}
