import { Component } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';

/** Aviso legal y privacidad: GoGaming es una demo sin actividad comercial. */
@Component({
  selector: 'app-legal',
  imports: [TranslateModule],
  templateUrl: './legal.html',
})
export class Legal {
  readonly contacto = 'danielgongar8+gogaming@gmail.com';
}
