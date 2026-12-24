Create an empty file named `on` here (`touch sim/precompile_optin/on`) to compile the coupled run into the
package image (`sim/src/precompile.jl`); delete it to stop. Julia rebuilds the image when this directory's
listing changes. For batteries that launch many processes: building the image took about 8 minutes on a
loaded 4-core machine, against about 90 s of compilation saved in every process.
