// Fixed release dates (US Eastern time) for the sources that can't be read automatically.
//
// BLS blocks automated downloads of its calendar, so CPI and jobs-report dates are copied
// from its official schedules. Refresh once a year, when BLS publishes the next year:
//   https://www.bls.gov/schedule/news_release/cpi.htm
//   https://www.bls.gov/schedule/news_release/empsit.htm
// FOMC and BEA (PCE, GDP) dates are read live in src/calendar.mjs; the FOMC list below is
// only a fallback if the Fed's page can't be read.

export const BLS_EVENTS = {
  cpi: {   // Consumer Price Index, 08:30 ET. Copied 30 Nov 2026.
    name: 'US CPI',
    time: '08:30',
    dates: ['2026-12-10', '2027-01-13', '2027-02-11', '2027-03-10', '2027-04-13', '2027-05-12', '2027-06-10',
            '2027-07-14', '2027-08-11', '2027-09-14', '2027-10-14', '2027-11-10', '2027-12-10'],
  },
  jobs: {  // Employment Situation (payrolls, unemployment), 08:30 ET. Copied 30 Nov 2026.
    name: 'US jobs report',
    time: '08:30',
    dates: ['2026-12-04', '2027-01-08', '2027-02-05', '2027-03-05', '2027-04-02', '2027-05-07', '2027-06-04',
            '2027-07-02', '2027-08-06', '2027-09-03', '2027-10-08', '2027-11-05', '2027-12-03'],
  },
};

// FOMC decision days (statement 14:00 ET). From federalreserve.gov, 30 Nov 2026. Fallback only.
export const FOMC_FALLBACK = ['2026-12-09', '2027-01-27', '2027-03-17', '2027-04-28', '2027-06-09',
                              '2027-07-28', '2027-09-15', '2027-10-27', '2027-11-17'];

// The last date in each fixed list; the dashboard warns when it gets close so the list is refreshed.
export const FIXED_LIST_ENDS = '2027-12-10';
