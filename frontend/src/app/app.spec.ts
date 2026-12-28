import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting, HttpTestingController } from '@angular/common/http/testing';
import { App } from './app';

describe('Profile registration', () => {
  beforeEach(() => TestBed.configureTestingModule({
    imports: [App], providers: [provideHttpClient(), provideHttpClientTesting()]
  }));

  function setup() {
    const fixture = TestBed.createComponent(App);
    TestBed.inject(HttpTestingController).expectOne('/api/occupations').flush(['Engineer', 'Other']);
    return fixture;
  }

  it('requires every field and rejects invalid submission', () => {
    const fixture = setup();
    expect(fixture.componentInstance.form.invalid).toBe(true);
    fixture.componentInstance.save();
    TestBed.inject(HttpTestingController).expectNone('/api/profiles');
  });
  it('validates calendar dates, including leap years', () => {
    const {form} = setup().componentInstance;
    form.controls.birthDay.setValue('29/02/2000');
    expect(form.controls.birthDay.valid).toBe(true);
    for (const date of ['29/02/2001', '31/04/2000', '2000-01-01', '01/01/0000', '01/01/9999']) {
      form.controls.birthDay.setValue(date);
      expect(form.controls.birthDay.invalid).toBe(true);
    }
  });
  it('converts a picker selection to DD/MM/YYYY and syncs manual dates', () => {
    const app = setup().componentInstance;
    app.chooseBirthDate({target: {value: '2000-02-29'}} as unknown as Event);
    expect(app.form.controls.birthDay.value).toBe('29/02/2000');
    expect(app.pickerDate).toBe('2000-02-29');
    app.form.controls.birthDay.setValue('23/04/2001');
    expect(app.pickerDate).toBe('2001-04-23');
    app.form.controls.birthDay.setValue('31/04/2001');
    expect(app.pickerDate).toBe('');
  });
  it('rejects invalid email and phone', () => {
    const {form} = setup().componentInstance;
    form.controls.email.setValue('bad-email');
    form.controls.phone.setValue('abc');
    expect(form.controls.email.invalid).toBe(true);
    expect(form.controls.phone.invalid).toBe(true);
  });
});
