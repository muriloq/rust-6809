/* Independent GCC/libgcc binary128 operations. Compile separately from the
 * fenv adapter, without LTO, so exception/rounding reads cannot be hoisted.
 */
__float128 reference_operation(unsigned char op,volatile __float128 a,volatile __float128 b) {
 switch(op) {case 0:return a+b;case 1:return a-b;case 2:return a*b;default:return a/b;}
}
