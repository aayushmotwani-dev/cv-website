mergeInto(LibraryManager.library, {
  CabinetReport: function (step, fault, amps, rpm) {
    window.dispatchEvent(new CustomEvent('cabinet', { detail: { step: UTF8ToString(step), fault: UTF8ToString(fault), amps: amps, rpm: rpm } }))
  }
})
