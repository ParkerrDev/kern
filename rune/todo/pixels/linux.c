static void paint(cairo_t *cr)
{
    double dx = 1, dy = 0, sx = 1, sy = 1;
    cairo_user_to_device_distance(cr, &dx, &dy);
    cairo_surface_get_device_scale(cairo_get_target(cr), &sx, &sy);
    int scale = dx*sx >= 1.5 ? 2 : 1;
    render(&scene, scale);
    cairo_surface_t *image = cairo_image_surface_create_for_data(
        bgra, CAIRO_FORMAT_RGB24, WIDTH*scale, HEIGHT*scale, WIDTH*scale*4);
    if (cairo_surface_status(image) != CAIRO_STATUS_SUCCESS)
        failed();
    cairo_surface_set_device_scale(image, scale, scale);
    cairo_save(cr);
    cairo_set_source_surface(cr, image, 0, 0);
    cairo_pattern_set_filter(cairo_get_source(cr), CAIRO_FILTER_NEAREST);
    cairo_paint(cr);
    cairo_restore(cr);
    cairo_surface_destroy(image);
}
