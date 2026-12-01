import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslateModule } from '@ngx-translate/core';

/** Franja visible en todas las páginas: GoGaming es una demo y los pagos son de prueba. */
@Component({
  selector: 'app-demo-banner',
  imports: [RouterLink, TranslateModule],
  templateUrl: './demo-banner.html',
})
export class DemoBanner {}
