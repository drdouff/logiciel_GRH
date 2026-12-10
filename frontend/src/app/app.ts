import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { Api } from './api';

interface UpdateInfo { current: string; latest: string | null; available: boolean; configured: boolean; notes: string }

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App implements OnInit {
  api = inject(Api);
  version = signal('');
  update = signal<UpdateInfo | null>(null);
  showUpdate = signal(false);
  busy = signal(false);

  async ngOnInit() {
    this.version.set((await this.api.get<{ version: string }>('/api/version')).version);
    this.check(true).catch(() => {}); // vérification discrète au démarrage
  }

  async check(silent = false) {
    this.busy.set(true);
    try {
      const info = await this.api.get<UpdateInfo>('/api/update/check');
      this.update.set(info);
      if (silent) return;
      if (!info.configured) this.api.notify('Les mises à jour ne sont pas encore configurées (dépôt de publication manquant).', true);
      else if (info.available) this.showUpdate.set(true);
      else this.api.notify(`Vous utilisez déjà la dernière version (${info.current}).`);
    } finally {
      this.busy.set(false);
    }
  }

  async install() {
    this.busy.set(true);
    try {
      const r = await this.api.post<{ message: string }>('/api/update/install');
      this.api.notify(r.message);
    } finally {
      this.busy.set(false);
      this.showUpdate.set(false);
    }
  }
}
