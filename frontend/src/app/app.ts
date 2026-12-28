import { Component, inject, signal, ElementRef, viewChild } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { ReactiveFormsModule, FormBuilder, Validators, AbstractControl, ValidationErrors } from '@angular/forms';

function birthDate(control: AbstractControl): ValidationErrors | null {
  const value = String(control.value ?? '');
  if (!value) return null;
  const match = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(value);
  if (!match) return { date: true };
  const [, d, m, y] = match;
  const date = new Date(0);
  date.setUTCFullYear(Number(y), Number(m) - 1, Number(d));
  const today = new Date();
  today.setUTCHours(0, 0, 0, 0);
  return Number(y) > 0 && date.getUTCFullYear() === Number(y) &&
    date.getUTCMonth() === Number(m) - 1 && date.getUTCDate() === Number(d) &&
    date <= today ? null : { date: true };
}

@Component({
  selector: 'app-root',
  imports: [ReactiveFormsModule],
  templateUrl: './app.html',
  styleUrl: './app.css'
})
export class App {
  private readonly fb = inject(FormBuilder).nonNullable;
  private readonly http = inject(HttpClient);
  readonly file = viewChild.required<ElementRef<HTMLInputElement>>('profileFile');
  readonly form = this.fb.group({
    firstName: ['', [Validators.required, Validators.maxLength(100), Validators.pattern(/.*\S.*/)]],
    lastName: ['', [Validators.required, Validators.maxLength(100), Validators.pattern(/.*\S.*/)]],
    email: ['', [Validators.required, Validators.email, Validators.maxLength(254)]],
    phone: ['', [Validators.required, Validators.pattern(/^\+?[0-9]{8,15}$/)]],
    birthDay: ['', [Validators.required, birthDate]],
    occupation: ['', Validators.required],
    sex: ['', Validators.required],
    profileBase64: ['', Validators.required]
  });
  readonly occupations = signal<string[]>([]);
  readonly busy = signal(false);
  readonly reading = signal(false);
  readonly fileName = signal('');
  readonly fileError = signal('');
  readonly submitted = signal(false);
  readonly serverError = signal('');
  readonly fieldErrors = signal<Record<string,string>>({});
  readonly savedId = signal<number | null>(null);
  private readVersion = 0;

  constructor() {
    this.http.get<string[]>('/api/occupations').subscribe({
      next: (values) => this.occupations.set(values),
      error: () => this.serverError.set('Unable to load occupations. Refresh to try again.')
    });
  }

  invalid(name: keyof typeof this.form.controls): boolean {
    const control = this.form.controls[name];
    return !!this.fieldErrors()[name] || (control.invalid && (control.touched || this.submitted()));
  }

  edit(name: string): void {
    const errors = { ...this.fieldErrors() };
    delete errors[name];
    this.fieldErrors.set(errors);
    this.savedId.set(null);
  }

  get pickerDate(): string {
    const control = this.form.controls.birthDay;
    if (!control.valid) return '';
    const [day, month, year] = control.value.split('/');
    return `${year}-${month}-${day}`;
  }

  get maxBirthDate(): string {
    return new Date().toISOString().slice(0, 10);
  }

  openBirthPicker(event: MouseEvent): void {
    const input = event.currentTarget as HTMLInputElement;
    try {
      input.showPicker?.();
      if (typeof input.showPicker === 'function') event.preventDefault();
    } catch {
      // Browsers without showPicker can use their native date input interaction.
    }
  }

  chooseBirthDate(event: Event): void {
    const iso = (event.target as HTMLInputElement).value;
    const control = this.form.controls.birthDay;
    const [year, month, day] = iso.split('-');
    control.setValue(iso ? `${day}/${month}/${year}` : '');
    control.markAsDirty();
    control.markAsTouched();
    this.edit('birthDay');
  }

  chooseFile(event: Event): void {
    const input = event.target as HTMLInputElement;
    const selected = input.files?.[0];
    const token = ++this.readVersion;
    this.reading.set(false);
    this.form.controls.profileBase64.reset('');
    this.fileName.set('');
    this.fileError.set('');
    this.edit('profileBase64');
    if (!selected) return;
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(selected.type) || selected.size > 2 * 1024 * 1024 || selected.size === 0) {
      this.fileError.set('Choose a PNG, JPEG or WebP image up to 2 MB.');
      input.value = '';
      return;
    }
    this.reading.set(true);
    const reader = new FileReader();
    reader.onload = () => {
      if (token !== this.readVersion) return;
      this.form.controls.profileBase64.setValue(String(reader.result).split(',')[1] ?? '');
      this.fileName.set(selected.name);
      this.reading.set(false);
    };
    reader.onerror = () => {
      if (token !== this.readVersion) return;
      this.fileError.set('Unable to read the image.');
      input.value = '';
      this.reading.set(false);
    };
    reader.readAsDataURL(selected);
  }

  reset(keepSuccess = false): void {
    ++this.readVersion;
    this.form.reset();
    this.file().nativeElement.value = '';
    this.fileName.set('');
    this.fileError.set('');
    this.reading.set(false);
    this.submitted.set(false);
    this.serverError.set('');
    this.fieldErrors.set({});
    if (!keepSuccess) this.savedId.set(null);
  }

  save(): void {
    if (this.busy() || this.reading()) return;
    this.submitted.set(true);
    this.form.markAllAsTouched();
    this.savedId.set(null);
    this.serverError.set('');
    this.fieldErrors.set({});
    if (this.form.invalid) return;
    this.busy.set(true);
    const value = this.form.getRawValue();
    this.http.post<{id:number;message:string}>('/api/profiles', {
      ...value, firstName: value.firstName.trim(), lastName: value.lastName.trim(),
      email: value.email.trim(), phone: value.phone.trim()
    }).subscribe({
      next: response => {
        this.reset(true);
        this.savedId.set(response.id);
        this.busy.set(false);
      },
      error: (error: HttpErrorResponse) => {
        this.fieldErrors.set(error.error?.errors ?? {});
        this.serverError.set(error.status === 400 ? 'Please check the highlighted fields.' : 'Unable to save data. Please try again.');
        this.busy.set(false);
      }
    });
  }
}
