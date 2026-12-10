import { Component, OnInit, inject, signal } from '@angular/core';
import { Api, fmt } from '../api';

interface Stats {
  total: number; actifs: number; en_conge: number; nouveaux: number; contrats_expirant: number; demandes_attente: number;
  par_service: { service: string; n: number }[];
  alertes: { type: string; date_fin: string; nom: string; prenom: string; matricule: string }[];
}

@Component({
  selector: 'app-dashboard',
  template: `
    <h2>Tableau de bord</h2>
    @if (s(); as d) {
      <div class="cards">
        @for (c of cards(d); track c[0]) { <div class="card stat"><span class="muted">{{ c[0] }}</span><strong>{{ c[1] }}</strong></div> }
      </div>
      <div class="two">
        <div class="card">
          <h3>Répartition par service</h3>
          @if (!d.par_service.length) { <p class="muted">Aucun employé enregistré.</p> }
          @for (x of d.par_service; track x.service) {
            <div class="bar-row"><span>{{ x.service }}</span><div class="bar"><div [style.width.%]="(x.n / max(d)) * 100"></div></div><b>{{ x.n }}</b></div>
          }
        </div>
        <div class="card">
          <h3>Alertes contrats (30 jours)</h3>
          @if (!d.alertes.length) { <p class="muted">Aucune échéance proche.</p> }
          @for (a of d.alertes; track $index) {
            <p>{{ a.prenom }} {{ a.nom }} ({{ a.matricule }}) — {{ a.type }} :
              <span class="pill" [class.bad]="a.date_fin < today" [class.warn]="a.date_fin >= today">{{ a.date_fin < today ? 'expiré le' : 'expire le' }} {{ f(a.date_fin) }}</span></p>
          }
        </div>
      </div>
    }
  `,
})
export class Dashboard implements OnInit {
  private api = inject(Api);
  s = signal<Stats | null>(null);
  today = new Date().toISOString().slice(0, 10);
  f = fmt;
  async ngOnInit() { this.s.set(await this.api.get<Stats>('/api/dashboard')); }
  max = (d: Stats) => Math.max(1, ...d.par_service.map((x) => x.n));
  cards = (d: Stats): [string, number][] => [
    ['Employés', d.total], ['Actifs', d.actifs], ['En congé aujourd’hui', d.en_conge],
    ['Recrutés (30 j)', d.nouveaux], ['Contrats à échéance', d.contrats_expirant], ['Demandes en attente', d.demandes_attente],
  ];
}
