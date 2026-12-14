static void paint(cairo_t *cr)
{
    render(&scene, &display);
    cairo_surface_t *image = cairo_image_surface_create_for_data(
        bgra, CAIRO_FORMAT_RGB24, WIDTH, HEIGHT, WIDTH*4);
    if (cairo_surface_status(image) != CAIRO_STATUS_SUCCESS)
        failed();
    cairo_save(cr);
    cairo_set_source_surface(cr, image, 0, 0);
    cairo_pattern_set_filter(cairo_get_source(cr), CAIRO_FILTER_NEAREST);
    cairo_paint(cr);
    cairo_restore(cr);
    cairo_surface_destroy(image);
}
