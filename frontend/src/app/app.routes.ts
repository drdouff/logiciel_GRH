import { Routes } from '@angular/router';
import { Dashboard } from './pages/dashboard';
import { Employees } from './pages/employees';
import { Contracts } from './pages/contracts';
import { Leaves } from './pages/leaves';
import { Reports } from './pages/reports';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'tableau-de-bord' },
  { path: 'tableau-de-bord', component: Dashboard },
  { path: 'employes', component: Employees },
  { path: 'contrats', component: Contracts },
  { path: 'conges', component: Leaves },
  { path: 'rapports', component: Reports },
  { path: '**', redirectTo: 'tableau-de-bord' },
];
