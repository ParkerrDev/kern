// Keep explicit path closures. Removing them changes joins in the eye and pin.
export default {
  multipass: true,
  floatPrecision: 6,
  plugins: [{
    name: "preset-default",
    params: {overrides: {convertPathData: {removeUseless: false}}}
  }]
};
