import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, STATUTS, fmt } from '../api';

interface Emp {
  id?: number; matricule?: string; nom: string; prenom: string; sexe: string | null; date_naissance: string | null;
  telephone: string | null; email: string | null; adresse: string | null; poste: string | null; service: string | null;
  date_embauche: string | null; salaire_base: number; statut: string;
}
const blank = (): Emp => ({ nom: '', prenom: '', sexe: null, date_naissance: null, telephone: null, email: null, adresse: null, poste: null, service: null, date_embauche: null, salaire_base: 0, statut: 'Actif' });

@Component({
  selector: 'app-employees',
  imports: [FormsModule],
  template: `
    <div class="row"><h2 class="grow">Employés</h2><button class="primary" (click)="form.set(blank())">Nouvel employé</button></div>
    <div class="row">
      <input class="grow" placeholder="Rechercher (nom, matricule, poste, service…)" [(ngModel)]="q" (ngModelChange)="load()" />
      <select [(ngModel)]="statut" (ngModelChange)="load()">
        <option value="">Tous (hors archivés)</option>
        @for (s of statuts; track s) { <option [value]="s">{{ s }}</option> }
      </select>
    </div>
    <div class="card table-wrap">
      <table>
        <thead><tr><th>Matricule</th><th>Nom</th><th>Poste</th><th>Service</th><th>Embauche</th><th>Statut</th><th>Salaire de base</th><th></th></tr></thead>
        <tbody>
          @for (e of rows(); track e.id) {
            <tr>
              <td>{{ e.matricule }}</td><td>{{ e.nom }} {{ e.prenom }}</td><td>{{ e.poste || '—' }}</td><td>{{ e.service || '—' }}</td>
              <td>{{ f(e.date_embauche) }}</td><td><span class="pill" [class.ok]="e.statut === 'Actif'">{{ e.statut }}</span></td><td>{{ e.salaire_base }}</td>
              <td class="act">
                <button class="ghost" (click)="form.set({ ...e })">Modifier</button>
                @if (e.statut !== 'Archivé') { <button class="ghost" (click)="archive(e)">Archiver</button> }
                @else { <button class="danger" (click)="remove(e)">Supprimer</button> }
              </td>
            </tr>
          } @empty { <tr><td colspan="8" class="muted">Aucun employé trouvé.</td></tr> }
        </tbody>
      </table>
    </div>

    @if (form(); as m) {
      <div class="back">
        <form class="card modal" (ngSubmit)="save()">
          <h3>{{ m.id ? 'Modifier ' + m.matricule : 'Nouvel employé' }}</h3>
          @if (!m.id) { <p class="muted small">Le matricule est généré automatiquement.</p> }
          <div class="grid">
            <label>Nom *<input name="nom" [(ngModel)]="m.nom" required /></label>
            <label>Prénom *<input name="prenom" [(ngModel)]="m.prenom" required /></label>
            <label>Sexe<select name="sexe" [(ngModel)]="m.sexe"><option [ngValue]="null">—</option><option value="M">Masculin</option><option value="F">Féminin</option></select></label>
            <label>Date de naissance<input type="date" name="dn" [(ngModel)]="m.date_naissance" /></label>
            <label>Téléphone<input name="tel" [(ngModel)]="m.telephone" /></label>
            <label>E-mail<input type="email" name="email" [(ngModel)]="m.email" /></label>
            <label>Adresse<input name="adr" [(ngModel)]="m.adresse" /></label>
            <label>Poste<input name="poste" [(ngModel)]="m.poste" /></label>
            <label>Service<input name="service" [(ngModel)]="m.service" /></label>
            <label>Date d’embauche<input type="date" name="de" [(ngModel)]="m.date_embauche" /></label>
            <label>Salaire de base<input type="number" min="0" name="sal" [(ngModel)]="m.salaire_base" /></label>
            <label>Statut<select name="statut" [(ngModel)]="m.statut">@for (s of statuts; track s) { <option [value]="s">{{ s }}</option> }</select></label>
          </div>
          <div class="row end"><button type="button" class="ghost" (click)="form.set(null)">Annuler</button><button class="primary">Enregistrer</button></div>
        </form>
      </div>
    }
  `,
  styles: [`.back { position: fixed; inset: 0; background: #0007; display: grid; place-items: center; z-index: 30; padding: 20px; } .modal { width: min(820px, 100%); max-height: 92vh; overflow: auto; margin: 0; }`],
})
export class Employees implements OnInit {
  private api = inject(Api);
  rows = signal<Emp[]>([]);
  form = signal<Emp | null>(null);
  q = ''; statut = '';
  statuts = STATUTS; f = fmt; blank = blank;

  ngOnInit() { return this.load(); }
  async load() { this.rows.set(await this.api.get<Emp[]>('/api/employees', { q: this.q, statut: this.statut })); }

  async save() {
    const m = this.form()!;
    const { id, matricule, ...body } = m as Emp & { id?: number; matricule?: string };
    const clean = Object.fromEntries(Object.entries(body).map(([k, v]) => [k, v === '' ? null : v]));
    if (id) await this.api.put(`/api/employees/${id}`, clean);
    else { const r = await this.api.post<{ matricule: string }>('/api/employees', clean); this.api.notify(`Employé créé — matricule ${r.matricule}`); }
    this.form.set(null);
    await this.load();
  }

  async archive(e: Emp) {
    if (!confirm(`Archiver le dossier de ${e.prenom} ${e.nom} ?`)) return;
    const { id, matricule, ...body } = e;
    await this.api.put(`/api/employees/${id}`, { ...body, statut: 'Archivé' });
    this.api.notify('Dossier archivé.');
    await this.load();
  }

  async remove(e: Emp) {
    if (!confirm(`Supprimer DÉFINITIVEMENT ${e.prenom} ${e.nom} ? Cette action est irréversible.`)) return;
    await this.api.del(`/api/employees/${e.id}`);
    this.api.notify('Dossier supprimé.');
    await this.load();
  }
}
