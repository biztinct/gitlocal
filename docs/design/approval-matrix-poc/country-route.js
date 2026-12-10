/* Interactive draft of the People step for an employee's leave request. */
(function (P) {
  const countries = ['Vietnam', 'India', 'Australia', 'Indonesia', 'Singapore', 'Thailand'];
  const approvers = ['thao', 'nithya', 'monica', 'duc'];
  const esc = P.esc;
  P.crumbs.countryRoute = ['Settings', 'Approval Matrix', 'Leave', 'People'];

  function option(value, label, selected, disabled = false) {
    return `<option value="${esc(value)}" ${value === selected ? 'selected' : ''} ${disabled ? 'disabled' : ''}>${esc(label)}</option>`;
  }

  P.actions.addCountryRule = function () {
    const draft = P.state.screen === 'builder' ? P.state.builder.picker.who : P.state.countryRoute;
    const country = countries.find(name => !draft.rules.some(rule => rule.country === name));
    if (country) draft.rules.push({country, person: ''});
  };
  P.actions.removeCountryRule = function (index) {
    (P.state.screen === 'builder' ? P.state.builder.picker.who : P.state.countryRoute).rules.splice(Number(index), 1);
  };

  function ruleRow(rule, i, rules, prefix = 'countryRoute', label = 'First approver') {
    const path = prefix + '.rules.' + i;
    return `<div class="country-rule">
      <label class="field">Country of work<select class="input" data-bind="${path}.country">
        ${countries.map(name => option(name, name, rule.country,
          rules.some((other, j) => i !== j && other.country === name))).join('')}
      </select></label>
      <label class="field">${label}<select class="input" aria-label="${label} for ${esc(rule.country)}" data-bind="${path}.person">
        ${option('', 'Choose a person', rule.person)}
        ${approvers.map(key => option(key, P.pname(key), rule.person)).join('')}
      </select></label>
      <button class="btn ghost xs" data-act="removeCountryRule" data-arg="${i}" aria-label="Remove ${esc(rule.country)} rule">${ic('trash', 14)} Remove</button>
    </div>`;
  }

  P.countryPicker = function (who) {
    return `<div class="ex"><p>The pay run uses the preparer’s country of work for this step.</p>
      ${who.rules.map((rule, i) => ruleRow(rule, i, who.rules, 'builder.picker.who', 'Approver')).join('')}
      <button class="btn ghost" data-act="addCountryRule" ${who.rules.length === countries.length ? 'disabled' : ''}>Add country rule</button>
      <div class="country-fallback">Otherwise → The preparer’s manager (including a blank country)</div></div>`;
  };
  P.countryExample = value => `<label class="field">Preparer’s country of work<select class="input" data-bind="builder.example.workCountry">
    ${countries.map(name => option(name, name, value)).join('')}${option('', 'Blank country', value)}</select></label>`;
  P.actions.previewBuilderCountry = function () {
    const b = P.state.builder;
    b.step = 2;
    P.actions.go('builder');
    const step = b.steps.find(st => st.kind !== 'notify' && st.kind !== 'fast');
    if (step) {
      P.actions.pickerOpen(step.id);
      P.actions.pickMode('country');
    }
  };

  P.screens.countryRoute = function (state) {
    const draft = state.countryRoute ||= {
      mode: 'country', example: 'Vietnam',
      rules: [{country: 'Vietnam', person: 'thao'}, {country: 'India', person: ''}]
    };
    const byCountry = draft.mode === 'country';
    const match = byCountry && draft.rules.find(rule => rule.country === draft.example);
    const result = match ? (match.person ? P.pname(match.person) : 'Choose an approver for ' + match.country)
      : 'The employee’s manager';
    const reason = match ? match.country + ' rule' : byCountry ? 'Otherwise rule' : 'Manager approval';
    return `<div class="country-page">
      <button class="btn quiet" data-act="go" data-arg="matrix">${ic('arrowLeft', 14)} Approval Matrix</button>
      <div class="hero"><div><div class="eyebrow">Leave · People</div><h1>First approval</h1></div></div>
      <div class="country-layout"><section class="panel">
        <label class="field">Who decides?<select class="input" data-bind="countryRoute.mode">
          ${option('country', 'Choose by country of work', draft.mode)}
          ${option('manager', 'Their manager', draft.mode)}
        </select></label>
        ${byCountry ? `<p>Use the country of work of the employee requesting leave.</p>
          ${draft.rules.map((rule, i) => ruleRow(rule, i, draft.rules)).join('')}
          <button class="btn ghost" data-act="addCountryRule" ${draft.rules.length === countries.length ? 'disabled' : ''}>${ic('plus', 14)} Add country rule</button>
          <div class="country-fallback"><b>Otherwise → The employee’s manager</b><p>Applies when the country is blank or has no rule.</p></div>` : ''}
      </section><aside class="panel country-preview"><h2>Try an example</h2>
        <label class="field">Employee’s country of work<select class="input" data-bind="countryRoute.example">
          ${countries.map(name => option(name, name, draft.example)).join('')}${option('', 'Blank country', draft.example)}
        </select></label>
        <div class="country-result" aria-live="polite"><small>${esc(reason)}</small><strong>${esc(result)}</strong></div>
      </aside></div></div>`;
  };
  if (location.hash === '#country-rules') P.state.screen = 'countryRoute';
})(window.POC);
