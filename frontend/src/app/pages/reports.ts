import { Component, OnInit, inject, signal } from '@angular/core';
import { Api } from '../api';

@Component({
  selector: 'app-reports',
  template: `
    <h2>Rapports</h2>
    <p class="muted">Chaque rapport est enregistré dans le dossier <b>Documents › GRH › Rapports</b> puis ouvert automatiquement.</p>
    <div class="card table-wrap">
      <table>
        <tbody>
          @for (r of list(); track r.id) {
            <tr>
              <td>{{ r.titre }}</td>
              <td class="act">
                <button class="primary" [disabled]="busy() !== ''" (click)="save(r.id, 'xlsx')">{{ busy() === r.id + 'xlsx' ? '…' : 'Excel' }}</button>
                <button class="primary" [disabled]="busy() !== ''" (click)="save(r.id, 'pdf')">{{ busy() === r.id + 'pdf' ? '…' : 'PDF' }}</button>
              </td>
            </tr>
          }
        </tbody>
      </table>
    </div>
    @if (last()) { <p class="muted">Dernier fichier : {{ last() }}</p> }
  `,
})
export class Reports implements OnInit {
  private api = inject(Api);
  list = signal<{ id: string; titre: string }[]>([]);
  busy = signal('');
  last = signal('');

  async ngOnInit() { this.list.set(await this.api.get('/api/reports')); }

  async save(id: string, fmt: 'xlsx' | 'pdf') {
    this.busy.set(id + fmt);
    try {
      const r = await this.api.post<{ fichier: string }>(`/api/reports/${id}.${fmt}/save`);
      this.last.set(r.fichier);
      this.api.notify('Rapport enregistré et ouvert.');
    } finally {
      this.busy.set('');
    }
  }
}
